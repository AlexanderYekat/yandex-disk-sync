# Requirements Document

## Introduction

Система двусторонней синхронизации файлов между локальными папками на компьютере и папками на Яндекс.Диске. Система автоматически отслеживает появление новых файлов в указанных папках и перемещает их в соответствующие папки на другой стороне (локальная папка ↔ Яндекс.Диск), удаляя файлы из исходной папки после успешной передачи.

## Glossary

- **SyncSystem**: Система синхронизации файлов между локальными папками и Яндекс.Диском
- **LocalFolder**: Локальная папка на компьютере пользователя, которая мониторится системой
- **YandexFolder**: Папка на Яндекс.Диске, которая мониторится системой
- **FileTransfer**: Процесс копирования файла из исходной папки в целевую папку
- **SourceFile**: Файл, который появился в мониторируемой папке и должен быть передан
- **OAuth-Token**: Токен авторизации для доступа к Яндекс.Диск API
- **SyncPair**: Пара папок (локальная и на Яндекс.Диске), между которыми происходит синхронизация

## Requirements

### Requirement 1

**User Story:** Как пользователь, я хочу автоматически загружать файлы с локального компьютера на Яндекс.Диск, чтобы не делать это вручную

#### Acceptance Criteria

1. WHEN SourceFile appears in LocalFolder, THE SyncSystem SHALL upload SourceFile to corresponding YandexFolder within 5 seconds
2. WHEN FileTransfer to YandexFolder completes successfully, THE SyncSystem SHALL delete SourceFile from LocalFolder
3. IF FileTransfer to YandexFolder fails, THEN THE SyncSystem SHALL log error message and retry FileTransfer after 10 seconds
4. THE SyncSystem SHALL support monitoring of two LocalFolder instances simultaneously
5. WHEN SourceFile with same name exists in YandexFolder, THE SyncSystem SHALL overwrite existing file in YandexFolder

### Requirement 2

**User Story:** Как пользователь, я хочу автоматически скачивать файлы с Яндекс.Диска на локальный компьютер, чтобы получать файлы без ручного скачивания

#### Acceptance Criteria

1. WHEN SourceFile appears in YandexFolder, THE SyncSystem SHALL download SourceFile to corresponding LocalFolder within 5 seconds
2. WHEN FileTransfer to LocalFolder completes successfully, THE SyncSystem SHALL delete SourceFile from YandexFolder
3. IF FileTransfer to LocalFolder fails, THEN THE SyncSystem SHALL log error message and retry FileTransfer after 10 seconds
4. THE SyncSystem SHALL support monitoring of two YandexFolder instances simultaneously
5. WHEN SourceFile with same name exists in LocalFolder, THE SyncSystem SHALL overwrite existing file in LocalFolder

### Requirement 3

**User Story:** Как пользователь, я хочу настроить пары папок для синхронизации через конфигурационный файл, чтобы легко управлять настройками

#### Acceptance Criteria

1. THE SyncSystem SHALL read configuration from JSON file at startup
2. THE SyncSystem SHALL validate OAuth-Token before starting monitoring
3. THE SyncSystem SHALL validate existence of LocalFolder paths before starting monitoring
4. THE SyncSystem SHALL create YandexFolder if it does not exist before starting monitoring
5. IF configuration file is invalid or missing, THEN THE SyncSystem SHALL display error message and terminate

### Requirement 4

**User Story:** Как пользователь, я хочу видеть логи операций синхронизации, чтобы понимать что происходит с моими файлами

#### Acceptance Criteria

1. WHEN FileTransfer starts, THE SyncSystem SHALL log source path and destination path
2. WHEN FileTransfer completes successfully, THE SyncSystem SHALL log success message with file name
3. WHEN FileTransfer fails, THE SyncSystem SHALL log error message with failure reason
4. WHEN file deletion occurs, THE SyncSystem SHALL log deleted file path
5. THE SyncSystem SHALL write logs to both console output and log file

### Requirement 5

**User Story:** Как пользователь, я хочу безопасно остановить программу, чтобы не потерять файлы в процессе передачи

#### Acceptance Criteria

1. WHEN user sends interrupt signal (Ctrl+C), THE SyncSystem SHALL complete current FileTransfer operations before terminating
2. WHEN SyncSystem terminates, THE SyncSystem SHALL close all file handles and network connections
3. THE SyncSystem SHALL not delete SourceFile if FileTransfer is interrupted before completion
4. WHEN SyncSystem starts, THE SyncSystem SHALL check for incomplete transfers from previous session
5. THE SyncSystem SHALL display shutdown message when termination is complete
