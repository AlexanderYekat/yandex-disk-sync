# Design Document

## Overview

Система двусторонней синхронизации файлов построена на Go (Golang) с использованием библиотек `github.com/ilyabrin/disk` для работы с Яндекс.Диск API и `github.com/fsnotify/fsnotify` для мониторинга файловой системы. Программа работает как непрерывный процесс, отслеживающий изменения в локальных папках и периодически проверяющий изменения на Яндекс.Диске.

Ключевые технологии:
- Go 1.19+
- `github.com/ilyabrin/disk` - клиент для Яндекс.Диск REST API
- `github.com/fsnotify/fsnotify` - мониторинг файловой системы
- JSON - формат конфигурационного файла
- Context для управления таймаутами и отменой операций

## Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     SyncSystem                               │
│                                                              │
│  ┌──────────────────┐         ┌──────────────────┐         │
│  │ ConfigManager    │         │  YandexClient    │         │
│  │ - Load config    │────────▶│  - Upload files  │         │
│  │ - Validate       │         │  - Download files│         │
│  └──────────────────┘         │  - Delete files  │         │
│                                └──────────────────┘         │
│                                                              │
│  ┌──────────────────┐         ┌──────────────────┐         │
│  │ LocalMonitor     │         │ YandexMonitor    │         │
│  │ - Watch folders  │         │ - Poll folders   │         │
│  │ - Detect new     │         │ - Detect new     │         │
│  │   files          │         │   files          │         │
│  └──────────────────┘         └──────────────────┘         │
│         │                              │                    │
│         └──────────┬───────────────────┘                    │
│                    ▼                                         │
│         ┌──────────────────┐                                │
│         │  SyncCoordinator │                                │
│         │  - Queue transfers                                │
│         │  - Execute transfers                              │
│         │  - Handle errors                                  │
│         └──────────────────┘                                │
│                    │                                         │
│                    ▼                                         │
│         ┌──────────────────┐                                │
│         │  Logger          │                                │
│         │  - Console output                                 │
│         │  - File output                                    │
│         └──────────────────┘                                │
└─────────────────────────────────────────────────────────────┘
```

### Component Interaction Flow

1. **Startup**: ConfigManager загружает и валидирует конфигурацию
2. **Initialization**: YandexClient проверяет токен и создает папки на диске
3. **Monitoring**: LocalMonitor и YandexMonitor начинают отслеживание
4. **Event Detection**: При появлении файла создается событие
5. **Transfer**: SyncCoordinator выполняет передачу файла
6. **Cleanup**: После успешной передачи исходный файл удаляется
7. **Logging**: Все операции логируются

## Components and Interfaces

### 1. ConfigManager

**Responsibility**: Управление конфигурацией приложения

**Interface**:
```go
type ConfigManager struct {
    config *Config
}

func NewConfigManager(configPath string) (*ConfigManager, error)
func (cm *ConfigManager) LoadConfig() error
func (cm *ConfigManager) ValidateConfig() error
func (cm *ConfigManager) GetSyncPairs() []SyncPair
func (cm *ConfigManager) GetToken() string
```

**Configuration Format** (config.json):
```json
{
  "yandex_token": "YOUR_OAUTH_TOKEN_HERE",
  "sync_pairs": [
    {
      "local_folder": "C:/Users/Username/Folder1",
      "yandex_folder": "/sync/folder1"
    },
    {
      "local_folder": "C:/Users/Username/Folder2",
      "yandex_folder": "/sync/folder2"
    }
  ],
  "check_interval": 10,
  "retry_delay": 10,
  "log_file": "sync.log"
}
```

### 2. YandexClient

**Responsibility**: Взаимодействие с Яндекс.Диск API

**Interface**:
```go
type YandexClient struct {
    client *disk.Client
    ctx    context.Context
}

func NewYandexClient(token string) *YandexClient
func (yc *YandexClient) CheckToken(ctx context.Context) error
func (yc *YandexClient) UploadFile(ctx context.Context, localPath, yandexPath string) error
func (yc *YandexClient) DownloadFile(ctx context.Context, yandexPath, localPath string) error
func (yc *YandexClient) DeleteFile(ctx context.Context, yandexPath string) error
func (yc *YandexClient) CreateFolder(ctx context.Context, yandexPath string) error
func (yc *YandexClient) ListFiles(ctx context.Context, yandexPath string) ([]string, error)
func (yc *YandexClient) FileExists(ctx context.Context, yandexPath string) bool
```

**Implementation Notes**:
- Использует библиотеку `github.com/ilyabrin/disk`
- Все операции с файлами используют `disk.WithOverwrite()` для перезаписи
- Удаление файлов использует `disk.WithPermanently()`
- Context используется для таймаутов (60 секунд для upload/download, 30 секунд для других операций)

### 3. LocalMonitor

**Responsibility**: Мониторинг локальных папок на появление новых файлов

**Interface**:
```go
type LocalMonitor struct {
    watcher   *fsnotify.Watcher
    syncPairs []SyncPair
    callback  func(localPath, yandexPath string)
    done      chan bool
}

func NewLocalMonitor(syncPairs []SyncPair, callback func(string, string)) (*LocalMonitor, error)
func (lm *LocalMonitor) Start() error
func (lm *LocalMonitor) Stop() error
func (lm *LocalMonitor) addRecursive(path string) error
```

**Implementation Notes**:
- Использует `github.com/fsnotify/fsnotify`
- Рекурсивно добавляет все подпапки через `filepath.Walk()`
- Игнорирует директории, обрабатывает только файлы
- Обрабатывает события: Create, Write (для обновлений)
- Вызывает callback при обнаружении нового файла
- Использует goroutine для асинхронной обработки событий

### 4. YandexMonitor

**Responsibility**: Периодическая проверка папок на Яндекс.Диске

**Interface**:
```go
type YandexMonitor struct {
    client       *YandexClient
    syncPairs    []SyncPair
    callback     func(yandexPath, localPath string)
    interval     time.Duration
    knownFiles   map[string]bool
    done         chan bool
    mu           sync.Mutex
}

func NewYandexMonitor(client *YandexClient, syncPairs []SyncPair, 
                      callback func(string, string), interval int) *YandexMonitor
func (ym *YandexMonitor) Start()
func (ym *YandexMonitor) Stop()
func (ym *YandexMonitor) checkFolders(ctx context.Context)
```

**Implementation Notes**:
- Работает в отдельной goroutine
- Периодически (каждые `check_interval` секунд) проверяет папки через `time.Ticker`
- Отслеживает уже обработанные файлы через `map[string]bool`
- Использует `sync.Mutex` для thread-safe доступа к `knownFiles`
- Context используется для отмены операций при остановке

### 5. SyncCoordinator

**Responsibility**: Координация передачи файлов и обработка ошибок

**Interface**:
```go
type SyncCoordinator struct {
    client      *YandexClient
    logger      *SyncLogger
    retryDelay  time.Duration
    maxRetries  int
}

func NewSyncCoordinator(client *YandexClient, logger *SyncLogger, retryDelay int) *SyncCoordinator
func (sc *SyncCoordinator) TransferToYandex(ctx context.Context, localPath, yandexPath string) error
func (sc *SyncCoordinator) TransferToLocal(ctx context.Context, yandexPath, localPath string) error
func (sc *SyncCoordinator) handleTransferError(err error, source, dest string)
func (sc *SyncCoordinator) retryOperation(ctx context.Context, operation func() error) error
```

**Transfer Logic**:
1. Проверить существование исходного файла
2. Выполнить передачу (upload/download) с context timeout
3. Проверить успешность передачи
4. Удалить исходный файл
5. При ошибке - логировать и повторить через `retry_delay` секунд (максимум 3 попытки)

### 6. Logger

**Responsibility**: Логирование всех операций

**Interface**:
```go
type SyncLogger struct {
    logger *log.Logger
    file   *os.File
}

func NewSyncLogger(logFile string) (*SyncLogger, error)
func (sl *SyncLogger) Info(message string)
func (sl *SyncLogger) Error(message string)
func (sl *SyncLogger) Warning(message string)
func (sl *SyncLogger) Close() error
```

**Implementation Notes**:
- Использует стандартный пакет `log`
- Использует `io.MultiWriter` для вывода в консоль и файл одновременно
- Формат: `[TIMESTAMP] [LEVEL] message`
- Поддерживает цветной вывод в консоль (опционально)

## Data Models

### Config

```go
type Config struct {
    YandexToken   string     `json:"yandex_token"`
    SyncPairs     []SyncPair `json:"sync_pairs"`
    CheckInterval int        `json:"check_interval"`
    RetryDelay    int        `json:"retry_delay"`
    LogFile       string     `json:"log_file"`
}
```

### SyncPair

```go
type SyncPair struct {
    LocalFolder  string `json:"local_folder"`
    YandexFolder string `json:"yandex_folder"`
}

func (sp *SyncPair) Validate() error {
    // Проверяет существование локальной папки
    info, err := os.Stat(sp.LocalFolder)
    if err != nil {
        return fmt.Errorf("local folder does not exist: %w", err)
    }
    if !info.IsDir() {
        return fmt.Errorf("local path is not a directory")
    }
    return nil
}
```

### TransferTask

```go
type TransferTask struct {
    SourcePath  string
    DestPath    string
    Direction   string // "to_yandex" or "to_local"
    Timestamp   time.Time
    RetryCount  int
}
```

## Error Handling

### Error Categories

1. **Configuration Errors**
   - Отсутствие конфигурационного файла
   - Невалидный JSON
   - Отсутствие обязательных полей
   - **Action**: Вывести ошибку и завершить программу

2. **Authentication Errors**
   - Невалидный OAuth токен
   - Истекший токен
   - **Action**: Вывести ошибку и завершить программу

3. **File System Errors**
   - Локальная папка не существует
   - Нет прав доступа к папке
   - Недостаточно места на диске
   - **Action**: Логировать ошибку, пропустить операцию

4. **Network Errors**
   - Нет подключения к интернету
   - Таймаут запроса
   - Ошибка API Яндекс.Диска
   - **Action**: Логировать ошибку, повторить через `retry_delay` секунд

5. **File Transfer Errors**
   - Файл удален во время передачи
   - Файл заблокирован другим процессом
   - **Action**: Логировать ошибку, пропустить файл

### Retry Strategy

- Максимум 3 попытки для каждой операции передачи
- Задержка между попытками: `retry_delay` секунд (по умолчанию 10)
- После 3 неудачных попыток - пропустить файл и продолжить работу

### Graceful Shutdown

При получении сигнала прерывания (Ctrl+C):
1. Перехватить сигнал через `signal.Notify` (SIGINT, SIGTERM)
2. Отменить context для всех операций
3. Дождаться завершения текущих передач через `sync.WaitGroup`
4. Остановить мониторы (LocalMonitor, YandexMonitor)
5. Закрыть соединения и файлы
6. Записать финальное сообщение в лог
7. Завершить программу с кодом 0

## Testing Strategy

### Unit Tests

1. **ConfigManager Tests**
   - Загрузка валидной конфигурации
   - Обработка невалидного JSON
   - Валидация отсутствующих полей

2. **YandexClient Tests**
   - Проверка токена (mock API)
   - Upload файла (mock API)
   - Download файла (mock API)
   - Удаление файла (mock API)

3. **SyncCoordinator Tests**
   - Успешная передача файла
   - Обработка ошибок передачи
   - Retry логика

### Integration Tests

1. **End-to-End Local to Yandex**
   - Создать файл в локальной папке
   - Проверить появление на Яндекс.Диске
   - Проверить удаление из локальной папки

2. **End-to-End Yandex to Local**
   - Создать файл на Яндекс.Диске
   - Проверить появление в локальной папке
   - Проверить удаление с Яндекс.Диска

3. **Multiple Sync Pairs**
   - Проверить работу с двумя парами папок одновременно

### Manual Testing

1. Проверка работы с реальным Яндекс.Диском
2. Тестирование обработки больших файлов
3. Тестирование при отключении интернета
4. Тестирование graceful shutdown

## Performance Considerations

- **Watchdog**: Реагирует на события файловой системы практически мгновенно (< 1 секунда)
- **Yandex Polling**: Проверка каждые 10 секунд (настраивается)
- **File Transfer**: Зависит от размера файла и скорости интернета
- **Memory**: Минимальное использование памяти, файлы передаются потоком
- **CPU**: Низкая нагрузка, основное время - ожидание I/O операций

## Security Considerations

- OAuth токен хранится в конфигурационном файле (не в коде)
- Рекомендуется установить права доступа к config.json только для текущего пользователя
- Токен действителен 1 год, после чего требуется обновление
- Все операции логируются для аудита

## Deployment

### Requirements

```
Go 1.19+
github.com/ilyabrin/disk
github.com/fsnotify/fsnotify
```

### Installation Steps

1. Установить Go 1.19 или выше
2. Клонировать репозиторий или создать проект
3. Установить зависимости: `go mod download`
4. Получить OAuth токен на https://oauth.yandex.ru
5. Создать config.json с настройками
6. Скомпилировать: `go build -o yadisk-sync main.go`
7. Запустить программу: `./yadisk-sync` (или `yadisk-sync.exe` на Windows)

### Cross-compilation

```bash
# Для Windows
GOOS=windows GOARCH=amd64 go build -o yadisk-sync.exe main.go

# Для Linux
GOOS=linux GOARCH=amd64 go build -o yadisk-sync main.go

# Для macOS
GOOS=darwin GOARCH=amd64 go build -o yadisk-sync main.go
```

### Running as Service (Optional)

- **Windows**: Использовать NSSM (Non-Sucking Service Manager)
- **Linux**: Создать systemd service unit
- **macOS**: Использовать launchd
