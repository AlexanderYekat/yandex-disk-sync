# Design Document

## Overview

Система двусторонней синхронизации файлов построена на Python с использованием библиотек `yadisk` для работы с Яндекс.Диск API и `watchdog` для мониторинга файловой системы. Программа работает как непрерывный процесс, отслеживающий изменения в локальных папках и периодически проверяющий изменения на Яндекс.Диске.

Ключевые технологии:
- Python 3.8+
- `yadisk` - клиент для Яндекс.Диск REST API
- `watchdog` - мониторинг файловой системы
- JSON - формат конфигурационного файла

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
```python
class ConfigManager:
    def load_config(self, config_path: str) -> dict
    def validate_config(self, config: dict) -> bool
    def get_sync_pairs(self) -> List[SyncPair]
    def get_token(self) -> str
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
```python
class YandexClient:
    def __init__(self, token: str)
    def check_token(self) -> bool
    def upload_file(self, local_path: str, yandex_path: str) -> bool
    def download_file(self, yandex_path: str, local_path: str) -> bool
    def delete_file(self, yandex_path: str) -> bool
    def create_folder(self, yandex_path: str) -> bool
    def list_files(self, yandex_path: str) -> List[str]
    def file_exists(self, yandex_path: str) -> bool
```

**Implementation Notes**:
- Использует библиотеку `yadisk` (синхронный API)
- Все операции с файлами используют `overwrite=True` для перезаписи
- Удаление файлов использует `permanently=True`

### 3. LocalMonitor

**Responsibility**: Мониторинг локальных папок на появление новых файлов

**Interface**:
```python
class LocalMonitor:
    def __init__(self, sync_pairs: List[SyncPair], callback: Callable)
    def start(self) -> None
    def stop(self) -> None
    
class LocalFileHandler(FileSystemEventHandler):
    def on_created(self, event) -> None
```

**Implementation Notes**:
- Использует `watchdog.observers.Observer`
- Игнорирует директории, обрабатывает только файлы
- Вызывает callback при обнаружении нового файла

### 4. YandexMonitor

**Responsibility**: Периодическая проверка папок на Яндекс.Диске

**Interface**:
```python
class YandexMonitor:
    def __init__(self, client: YandexClient, sync_pairs: List[SyncPair], 
                 callback: Callable, interval: int)
    def start(self) -> None
    def stop(self) -> None
    def check_folders(self) -> None
```

**Implementation Notes**:
- Работает в отдельном потоке
- Периодически (каждые `check_interval` секунд) проверяет папки
- Отслеживает уже обработанные файлы, чтобы не обрабатывать повторно
- Использует set для хранения известных файлов

### 5. SyncCoordinator

**Responsibility**: Координация передачи файлов и обработка ошибок

**Interface**:
```python
class SyncCoordinator:
    def __init__(self, yandex_client: YandexClient, logger: Logger, 
                 retry_delay: int)
    def transfer_to_yandex(self, local_path: str, yandex_path: str) -> bool
    def transfer_to_local(self, yandex_path: str, local_path: str) -> bool
    def handle_transfer_error(self, error: Exception, source: str, 
                             dest: str) -> None
```

**Transfer Logic**:
1. Проверить существование исходного файла
2. Выполнить передачу (upload/download)
3. Проверить успешность передачи
4. Удалить исходный файл
5. При ошибке - логировать и повторить через `retry_delay` секунд

### 6. Logger

**Responsibility**: Логирование всех операций

**Interface**:
```python
class SyncLogger:
    def __init__(self, log_file: str)
    def info(self, message: str) -> None
    def error(self, message: str) -> None
    def warning(self, message: str) -> None
```

**Implementation Notes**:
- Использует стандартный модуль `logging`
- Выводит в консоль и файл одновременно
- Формат: `[TIMESTAMP] [LEVEL] message`

## Data Models

### SyncPair

```python
@dataclass
class SyncPair:
    local_folder: str
    yandex_folder: str
    
    def validate(self) -> bool:
        """Проверяет существование локальной папки"""
        return os.path.exists(self.local_folder) and os.path.isdir(self.local_folder)
```

### TransferTask

```python
@dataclass
class TransferTask:
    source_path: str
    dest_path: str
    direction: str  # 'to_yandex' or 'to_local'
    timestamp: float
    retry_count: int = 0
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
1. Установить флаг остановки
2. Дождаться завершения текущих передач
3. Остановить мониторы
4. Закрыть соединения
5. Записать финальное сообщение в лог
6. Завершить программу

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
Python 3.8+
yadisk>=3.0.0
watchdog>=3.0.0
```

### Installation Steps

1. Установить Python 3.8 или выше
2. Установить зависимости: `pip install yadisk watchdog`
3. Получить OAuth токен на https://oauth.yandex.ru
4. Создать config.json с настройками
5. Запустить программу: `python sync_main.py`

### Running as Service (Optional)

Для Windows можно использовать NSSM (Non-Sucking Service Manager) для запуска программы как службы.
