#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>
#include <FS.h>
#include <LittleFS.h>
#include <mbedtls/sha256.h>
#include <esp_system.h>

#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include <vector>

namespace DimaUsbReceiver {

static const uint8_t MAGIC_0 = 0xD1;
static const uint8_t MAGIC_1 = 0xA1;
static const uint8_t MSG_HELLO = 0x01;
static const uint8_t MSG_PKG_BEGIN = 0x10;
static const uint8_t MSG_FILE_BEGIN = 0x11;
static const uint8_t MSG_CHUNK = 0x12;
static const uint8_t MSG_FILE_END = 0x13;
static const uint8_t MSG_PKG_COMMIT = 0x14;
static const uint8_t MSG_PKG_ABORT = 0x15;
static const uint8_t MSG_RESULTS_PULL = 0x20;
static const uint8_t MSG_RESULTS_ACK = 0x21;
static const uint8_t MSG_STUDENT_SELECT = 0x22;
static const uint8_t MSG_HELLO_OK = 0x81;
static const uint8_t MSG_ACK = 0x80;
static const uint8_t MSG_RESULTS_DATA = 0xA0;
static const uint8_t MSG_ERROR = 0xFF;

static const uint32_t MAX_PAYLOAD = 16U * 1024U;
static const uint32_t MAX_CHUNK = 4096U;
static const uint32_t FRAME_HEADER_SIZE = 9U;
static const uint32_t FRAME_BUFFER_SIZE = FRAME_HEADER_SIZE + MAX_PAYLOAD + 4U;
static const uint32_t SERIAL_FRAME_TIMEOUT_MS = 5000U;
static const char* const PACKAGE_ROOT = "/packages";
static const char* const STAGING_ROOT = "/packages/.staging";
static const char* const SLOTS_ROOT = "/packages/slots";
static const char* const SELECTED_STUDENT_PATH = "/selected_student.json";
static const char* const RESULTS_PATH = "/results.jsonl";
static const char* const RESULTS_ACK_PATH = "/results.ack";

static uint8_t frameBuffer[FRAME_BUFFER_SIZE];
static size_t frameLength = 0;
static size_t expectedFrameLength = 0;
static uint32_t lastSerialByteAt = 0;
static bool storageAvailable = false;
static bool transferActive = false;
static bool fileOpen = false;
static uint32_t currentSequence = 0;
static uint32_t currentFileSize = 0;
static uint32_t currentFileBytes = 0;
static size_t currentFileIndex = 0;
static String packageId;
static uint32_t packageVersion = 0;
static String stagingPath;
static String finalSlotPath;
static String currentFilePath;
static String expectedFileHash;
static fs::File currentFile;
static JsonDocument packageManifest;
static std::vector<bool> verifiedFiles;
static mbedtls_sha256_context receiveSha256;
static bool receiveSha256Started = false;

static const uint32_t ACTIVE_RECORD_MAGIC = 0x44494D41U;
static const char* const ACTIVE_RECORD_PATH_0 = "/packages/active0.bin";
static const char* const ACTIVE_RECORD_PATH_1 = "/packages/active1.bin";

struct ActiveRecord {
  uint32_t magic;
  uint32_t generation;
  uint32_t packageVersion;
  char packageId[13];
  uint32_t checksum;
};

static ActiveRecord activeRecord;
static int activeRecordIndex = -1;
static bool activeRecordValid = false;
static char selectedStudentId[13] = {};
static char selectedStudentName[121] = {};
static bool selectedStudentValid = false;
static bool selectedStudentChanged = false;
static uint16_t resultSequence = 0;

static void sendError(uint16_t sequence, const char* code, const String& message);

static uint32_t readU32(const uint8_t* data) {
  return (static_cast<uint32_t>(data[0]) << 24) |
         (static_cast<uint32_t>(data[1]) << 16) |
         (static_cast<uint32_t>(data[2]) << 8) |
         static_cast<uint32_t>(data[3]);
}

static void writeU32(uint8_t* data, uint32_t value) {
  data[0] = static_cast<uint8_t>(value >> 24);
  data[1] = static_cast<uint8_t>(value >> 16);
  data[2] = static_cast<uint8_t>(value >> 8);
  data[3] = static_cast<uint8_t>(value);
}

static uint32_t crc32Update(uint32_t crc, const uint8_t* data, size_t length) {
  for (size_t i = 0; i < length; ++i) {
    crc ^= data[i];
    for (uint8_t bit = 0; bit < 8; ++bit) {
      crc = (crc >> 1) ^ (0xEDB88320UL & (0U - (crc & 1U)));
    }
  }
  return crc;
}

static uint32_t crc32(const uint8_t* data, size_t length) {
  return crc32Update(0xFFFFFFFFUL, data, length) ^ 0xFFFFFFFFUL;
}

static bool isHexId(const char* value, const char* prefix) {
  if (!value || !prefix) {
    return false;
  }
  const size_t prefixLength = strlen(prefix);
  if (prefixLength == 0 || strncmp(value, prefix, prefixLength) != 0 ||
      strlen(value) != prefixLength + 8) {
    return false;
  }
  for (size_t i = prefixLength; i < prefixLength + 8; ++i) {
    const char c = value[i];
    if (!((c >= '0' && c <= '9') || (c >= 'A' && c <= 'F'))) {
      return false;
    }
  }
  return true;
}

static bool isLowerSha256(const char* value) {
  if (!value || strlen(value) != 64) {
    return false;
  }
  for (size_t i = 0; i < 64; ++i) {
    const char c = value[i];
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) {
      return false;
    }
  }
  return true;
}

static bool isSafePackagePath(const char* path) {
  if (!path || !path[0] || path[0] == '/' || path[0] == '\\' || strlen(path) > 240) {
    return false;
  }

  String segment;
  for (const char* p = path; *p; ++p) {
    const char c = *p;
    if (c == '/') {
      if (segment.length() == 0 || segment == "." || segment == "..") {
        return false;
      }
      segment = "";
      continue;
    }
    if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
          (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '.' || c == ' ')) {
      return false;
    }
    segment += c;
  }
  if (segment.length() == 0 || segment == "." || segment == "..") {
    return false;
  }
  return strcmp(path, "roster.json") == 0 || strncmp(path, "content/", 8) == 0;
}

static String makePackageFolder(const char* id, uint32_t version) {
  return String(id) + "_v" + String(version);
}

static String makeSlotPath(const char* id, uint32_t version) {
  return String(SLOTS_ROOT) + "/" + makePackageFolder(id, version);
}

static bool ensureDirectory(const String& path) {
  if (path.length() == 0 || path[0] != '/') {
    return false;
  }
  if (LittleFS.exists(path)) {
    fs::File existing = LittleFS.open(path);
    const bool isDirectory = existing && existing.isDirectory();
    existing.close();
    return isDirectory;
  }

  for (size_t i = 1; i <= path.length(); ++i) {
    if (i == path.length() || path[i] == '/') {
      const String part = path.substring(0, i);
      if (!LittleFS.exists(part) && !LittleFS.mkdir(part)) {
        return false;
      }
    }
  }
  fs::File created = LittleFS.open(path);
  const bool isDirectory = created && created.isDirectory();
  created.close();
  return isDirectory;
}

static bool ensureParentDirectory(const String& filePath) {
  const int separator = filePath.lastIndexOf('/');
  if (separator < 0) {
    return false;
  }
  return separator == 0 || ensureDirectory(filePath.substring(0, separator));
}

static String childPath(const String& parent, const char* name) {
  String base = name ? String(name) : String();
  const int separator = base.lastIndexOf('/');
  if (separator >= 0) {
    base = base.substring(separator + 1);
  }
  return parent + "/" + base;
}

static bool removeTree(const String& path, uint8_t depth = 0) {
  if (depth > 16 || !LittleFS.exists(path)) {
    return depth <= 16;
  }
  fs::File entry = LittleFS.open(path);
  if (!entry) {
    return false;
  }
  if (!entry.isDirectory()) {
    entry.close();
    return LittleFS.remove(path);
  }

  entry.close();
  while (true) {
    entry = LittleFS.open(path);
    if (!entry || !entry.isDirectory()) {
      entry.close();
      return false;
    }
    fs::File child = entry.openNextFile();
    if (!child) {
      entry.close();
      break;
    }
    const bool isDirectory = child.isDirectory();
    const String name = childPath(path, child.name());
    child.close();
    entry.close();
    const bool removed = isDirectory ? removeTree(name, depth + 1) : LittleFS.remove(name);
    if (!removed) {
      return false;
    }
  }
  return LittleFS.rmdir(path);
}

static bool writeFile(const String& path, const uint8_t* data, size_t length) {
  if (!ensureParentDirectory(path)) {
    return false;
  }
  if (LittleFS.exists(path) && !LittleFS.remove(path)) {
    return false;
  }
  fs::File file = LittleFS.open(path, FILE_WRITE);
  if (!file) {
    return false;
  }
  const size_t written = file.write(data, length);
  file.flush();
  file.close();
  return written == length;
}

static void sendFrame(uint8_t messageType, uint16_t sequence,
                      const uint8_t* payload, uint32_t payloadLength) {
  if (payloadLength > MAX_PAYLOAD) {
    return;
  }
  uint8_t header[FRAME_HEADER_SIZE];
  header[0] = MAGIC_0;
  header[1] = MAGIC_1;
  header[2] = messageType;
  header[3] = static_cast<uint8_t>(sequence >> 8);
  header[4] = static_cast<uint8_t>(sequence);
  writeU32(header + 5, payloadLength);

  uint32_t checksum = crc32Update(0xFFFFFFFFUL, header + 2, FRAME_HEADER_SIZE - 2);
  if (payloadLength) {
    checksum = crc32Update(checksum, payload, payloadLength);
  }
  checksum ^= 0xFFFFFFFFUL;

  Serial.write(header, sizeof(header));
  if (payloadLength) {
    Serial.write(payload, payloadLength);
  }
  uint8_t crcBytes[4];
  writeU32(crcBytes, checksum);
  Serial.write(crcBytes, sizeof(crcBytes));
}

static void sendAck(uint16_t sequence) {
  sendFrame(MSG_ACK, sequence, nullptr, 0);
}

static void sendJsonFrame(uint8_t messageType, uint16_t sequence, JsonDocument& document) {
  uint8_t payload[2048];
  const size_t length = serializeJson(document, payload, sizeof(payload));
  if (length == 0 || length >= sizeof(payload)) {
    sendError(sequence, "BAD_STATE", "response JSON exceeds protocol buffer");
    return;
  }
  sendFrame(messageType, sequence, payload, static_cast<uint32_t>(length));
}

static void sendError(uint16_t sequence, const char* code, const String& message) {
  JsonDocument document;
  document["code"] = code;
  document["message"] = message;
  uint8_t payload[512];
  const size_t length = serializeJson(document, payload, sizeof(payload));
  if (length == 0 || length >= sizeof(payload)) {
    sendFrame(MSG_ERROR, sequence, nullptr, 0);
    return;
  }
  sendFrame(MSG_ERROR, sequence, payload, static_cast<uint32_t>(length));
}

static void closeCurrentFile() {
  if (fileOpen) {
    currentFile.flush();
    currentFile.close();
    fileOpen = false;
  }
  if (receiveSha256Started) {
    mbedtls_sha256_free(&receiveSha256);
    receiveSha256Started = false;
  }
}

static void clearTransferState() {
  closeCurrentFile();
  packageManifest.clear();
  verifiedFiles.clear();
  packageId = "";
  packageVersion = 0;
  stagingPath = "";
  finalSlotPath = "";
  currentFilePath = "";
  expectedFileHash = "";
  currentFileSize = 0;
  currentFileBytes = 0;
  currentFileIndex = 0;
  transferActive = false;
}

static bool abortTransfer() {
  closeCurrentFile();
  bool removed = true;
  if (stagingPath.length() && LittleFS.exists(stagingPath)) {
    removed = removeTree(stagingPath);
  }
  clearTransferState();
  return removed;
}

static bool readActiveRecord(int index, ActiveRecord& record) {
  const char* path = index == 0 ? ACTIVE_RECORD_PATH_0 : ACTIVE_RECORD_PATH_1;
  fs::File file = LittleFS.open(path, FILE_READ);
  if (!file) {
    return false;
  }
  const bool sizeMatches = file.size() == sizeof(record);
  const size_t read = sizeMatches ? file.read(reinterpret_cast<uint8_t*>(&record), sizeof(record)) : 0;
  file.close();
  if (!sizeMatches || read != sizeof(record) || record.magic != ACTIVE_RECORD_MAGIC ||
      !isHexId(record.packageId, "PKG-") || record.packageVersion == 0) {
    return false;
  }
  if (crc32(reinterpret_cast<const uint8_t*>(&record), offsetof(ActiveRecord, checksum)) != record.checksum) {
    return false;
  }
  return LittleFS.exists(makeSlotPath(record.packageId, record.packageVersion) + "/manifest.json");
}

static void refreshActiveRecord() {
  activeRecordValid = false;
  activeRecordIndex = -1;
  ActiveRecord first;
  ActiveRecord second;
  const bool firstValid = readActiveRecord(0, first);
  const bool secondValid = readActiveRecord(1, second);

  if (!firstValid && !secondValid) {
    return;
  }
  if (firstValid && (!secondValid || static_cast<int32_t>(first.generation - second.generation) > 0)) {
    activeRecord = first;
    activeRecordIndex = 0;
  } else {
    activeRecord = second;
    activeRecordIndex = 1;
  }
  activeRecordValid = true;
}

enum class ActivePackageStatus : uint8_t {
  Ready,
  StorageUnavailable,
  NotFound
};

struct ActivePackageInfo {
  char packageId[13];
  uint32_t packageVersion;
  String directory;
};

static ActivePackageStatus getActivePackageInfo(ActivePackageInfo& info) {
  info.packageId[0] = '\0';
  info.packageVersion = 0;
  info.directory = "";

  if (!storageAvailable) {
    return ActivePackageStatus::StorageUnavailable;
  }

  refreshActiveRecord();
  if (!activeRecordValid) {
    return ActivePackageStatus::NotFound;
  }

  memcpy(info.packageId, activeRecord.packageId, sizeof(info.packageId));
  info.packageVersion = activeRecord.packageVersion;
  info.directory = makeSlotPath(info.packageId, info.packageVersion);
  return ActivePackageStatus::Ready;
}

static bool findActiveStudent(const char* studentId, char* displayName,
                              size_t displayNameCapacity) {
  if (!isHexId(studentId, "STU-") || !displayName ||
      displayNameCapacity == 0) {
    return false;
  }
  ActivePackageInfo activePackage;
  if (getActivePackageInfo(activePackage) != ActivePackageStatus::Ready) {
    return false;
  }
  fs::File rosterFile =
    LittleFS.open(activePackage.directory + "/roster.json", FILE_READ);
  if (!rosterFile) {
    return false;
  }
  JsonDocument roster;
  const DeserializationError parseError = deserializeJson(roster, rosterFile);
  rosterFile.close();
  if (parseError) {
    return false;
  }
  JsonArrayConst students = roster["students"].as<JsonArrayConst>();
  for (JsonObjectConst student : students) {
    const char* rosterStudentId = student["student_id"].as<const char*>();
    const char* name = student["display_name"].as<const char*>();
    if (rosterStudentId && name && strcmp(rosterStudentId, studentId) == 0) {
      const size_t nameLength = strlen(name);
      if (nameLength == 0 || nameLength >= displayNameCapacity) {
        return false;
      }
      memcpy(displayName, name, nameLength + 1);
      return true;
    }
  }
  return false;
}

static bool persistSelectedStudent(const char* studentId,
                                   const char* displayName) {
  JsonDocument record;
  record["student_id"] = studentId;
  record["display_name"] = displayName;
  char serialized[1024];
  const size_t length = serializeJson(record, serialized, sizeof(serialized));
  if (length == 0 || length >= sizeof(serialized) ||
      !writeFile(SELECTED_STUDENT_PATH,
                 reinterpret_cast<const uint8_t*>(serialized), length)) {
    return false;
  }
  strncpy(selectedStudentId, studentId, sizeof(selectedStudentId) - 1);
  strncpy(selectedStudentName, displayName, sizeof(selectedStudentName) - 1);
  selectedStudentValid = true;
  selectedStudentChanged = true;
  return true;
}

static bool restoreSelectedStudent() {
  selectedStudentValid = false;
  memset(selectedStudentId, 0, sizeof(selectedStudentId));
  memset(selectedStudentName, 0, sizeof(selectedStudentName));
  if (!LittleFS.exists(SELECTED_STUDENT_PATH)) {
    return true;
  }
  fs::File file = LittleFS.open(SELECTED_STUDENT_PATH, FILE_READ);
  if (!file) {
    Serial.println("Could not read the saved student selection");
    return false;
  }
  JsonDocument record;
  const DeserializationError parseError = deserializeJson(record, file);
  file.close();
  const char* studentId = record["student_id"].as<const char*>();
  char displayName[sizeof(selectedStudentName)] = {};
  if (parseError || !studentId ||
      !findActiveStudent(studentId, displayName, sizeof(displayName)) ||
      strlen(studentId) >= sizeof(selectedStudentId)) {
    selectedStudentChanged = false;
    Serial.println("Saved student selection is invalid for the active package");
    return false;
  }
  strncpy(selectedStudentId, studentId, sizeof(selectedStudentId) - 1);
  strncpy(selectedStudentName, displayName, sizeof(selectedStudentName) - 1);
  selectedStudentValid = true;
  selectedStudentChanged = false;
  return true;
}

static bool clearSelectedStudent() {
  if (LittleFS.exists(SELECTED_STUDENT_PATH) &&
      !LittleFS.remove(SELECTED_STUDENT_PATH)) {
    return false;
  }
  memset(selectedStudentId, 0, sizeof(selectedStudentId));
  memset(selectedStudentName, 0, sizeof(selectedStudentName));
  selectedStudentValid = false;
  selectedStudentChanged = true;
  return true;
}

static bool hasSelectedStudent() {
  return selectedStudentValid;
}

static const char* getSelectedStudentName() {
  return selectedStudentValid ? selectedStudentName : "";
}

static bool takeSelectedStudentChanged() {
  const bool changed = selectedStudentChanged;
  selectedStudentChanged = false;
  return changed;
}

static bool cleanupOldPackageSlots(const String& keepPath) {
  if (!LittleFS.exists(SLOTS_ROOT)) {
    return true;
  }
  fs::File root = LittleFS.open(SLOTS_ROOT, FILE_READ);
  if (!root) {
    return false;
  }
  if (!root.isDirectory()) {
    root.close();
    return false;
  }

  std::vector<String> stalePaths;
  while (true) {
    fs::File child = root.openNextFile();
    if (!child) {
      break;
    }
    const bool isDirectory = child.isDirectory();
    const String path = childPath(SLOTS_ROOT, child.name());
    child.close();
    if (isDirectory && path != keepPath) {
      stalePaths.push_back(path);
    }
  }
  root.close();

  for (const String& path : stalePaths) {
    if (!removeTree(path)) {
      return false;
    }
  }
  return true;
}

static bool saveActiveRecord(const char* id, uint32_t version) {
  ActiveRecord record;
  memset(&record, 0, sizeof(record));
  record.magic = ACTIVE_RECORD_MAGIC;
  record.generation = activeRecordValid ? activeRecord.generation + 1 : 1;
  record.packageVersion = version;
  strncpy(record.packageId, id, sizeof(record.packageId) - 1);
  record.checksum = crc32(reinterpret_cast<const uint8_t*>(&record), offsetof(ActiveRecord, checksum));

  const int targetIndex = activeRecordIndex == 0 ? 1 : 0;
  const char* targetPath = targetIndex == 0 ? ACTIVE_RECORD_PATH_0 : ACTIVE_RECORD_PATH_1;
  if (LittleFS.exists(targetPath) && !LittleFS.remove(targetPath)) {
    return false;
  }
  fs::File output = LittleFS.open(targetPath, FILE_WRITE);
  if (!output) {
    return false;
  }
  const size_t written = output.write(reinterpret_cast<const uint8_t*>(&record), sizeof(record));
  output.flush();
  output.close();
  if (written != sizeof(record)) {
    return false;
  }

  ActiveRecord verified;
  if (!readActiveRecord(targetIndex, verified) ||
      verified.generation != record.generation ||
      verified.packageVersion != version ||
      strcmp(verified.packageId, id) != 0) {
    return false;
  }
  activeRecord = verified;
  activeRecordIndex = targetIndex;
  activeRecordValid = true;
  return true;
}

static void sendHello(uint16_t sequence, const uint8_t* payload, size_t length) {
  JsonDocument request;
  const DeserializationError parseError = deserializeJson(request, payload, length);
  if (parseError || request["protocol"].as<uint8_t>() != 1) {
    sendError(sequence, "VERSION", "USB protocol version 1 is required");
    return;
  }

  refreshActiveRecord();
  JsonDocument response;
  response["protocol"] = 1;
  char id[13];
  const uint32_t chipId = static_cast<uint32_t>(ESP.getEfuseMac());
  snprintf(id, sizeof(id), "BOX-%08lX", static_cast<unsigned long>(chipId));
  response["device_id"] = id;
  response["firmware"] = "dima-portal-1";
  if (activeRecordValid) {
    JsonObject active = response["active_package"].to<JsonObject>();
    active["package_id"] = activeRecord.packageId;
    active["package_version"] = activeRecord.packageVersion;
  } else {
    response["active_package"] = nullptr;
  }
  const uint64_t total = storageAvailable ? LittleFS.totalBytes() : 0;
  const uint64_t used = storageAvailable ? LittleFS.usedBytes() : 0;
  response["free_bytes"] = total > used ? total - used : 0;
  sendJsonFrame(MSG_HELLO_OK, sequence, response);
}

static void selectStudent(uint16_t sequence, const uint8_t* payload,
                          size_t length) {
  if (!storageAvailable) {
    sendError(sequence, "UNSUPPORTED", "ESP32 flash storage is unavailable");
    return;
  }
  JsonDocument request;
  if (deserializeJson(request, payload, length)) {
    sendError(sequence, "BAD_FRAME", "STUDENT_SELECT requires valid JSON");
    return;
  }
  const char* studentId = request["student_id"].as<const char*>();
  char displayName[sizeof(selectedStudentName)] = {};
  if (!studentId || !findActiveStudent(studentId, displayName,
                                       sizeof(displayName))) {
    sendError(sequence, "BAD_STATE",
              "student is not present in the active package roster");
    return;
  }
  if (!persistSelectedStudent(studentId, displayName)) {
    sendError(sequence, "NO_SPACE",
              "could not save the selected student in ESP32 flash storage");
    return;
  }
  sendAck(sequence);
}

static bool findManifestFile(const char* path, size_t& index, JsonObjectConst& result) {
  JsonArrayConst files = packageManifest["files"].as<JsonArrayConst>();
  for (JsonObjectConst entry : files) {
    const char* manifestPath = entry["path"].as<const char*>();
    if (manifestPath && strcmp(manifestPath, path) == 0) {
      result = entry;
      return true;
    }
    ++index;
  }
  return false;
}

static void beginPackage(uint16_t sequence, const uint8_t* payload, size_t length) {
  if (!storageAvailable) {
    sendError(sequence, "UNSUPPORTED", "ESP32 flash storage is unavailable");
    return;
  }
  if (!abortTransfer()) {
    sendError(sequence, "BAD_STATE", "could not remove the previous staging package");
    return;
  }

  JsonDocument request;
  const DeserializationError parseError = deserializeJson(request, payload, length);
  if (parseError) {
    sendError(sequence, "BAD_FRAME", String("invalid package manifest JSON: ") + parseError.c_str());
    return;
  }
  JsonObjectConst manifest = request["manifest"].as<JsonObjectConst>();
  if (manifest.isNull() || manifest["schema_version"].as<uint8_t>() != 1 ||
      manifest["min_reader_version"].as<uint8_t>() > 1) {
    sendError(sequence, "VERSION", "unsupported package schema or reader version");
    return;
  }
  const char* id = manifest["package_id"].as<const char*>();
  const uint32_t version = manifest["package_version"].as<uint32_t>();
  JsonArrayConst files = manifest["files"].as<JsonArrayConst>();
  if (!isHexId(id, "PKG-") || version == 0 || files.isNull()) {
    sendError(sequence, "BAD_FRAME", "manifest is missing valid package ID, version, or files");
    return;
  }

  uint64_t totalBytes = 0;
  for (JsonObjectConst entry : files) {
    const char* path = entry["path"].as<const char*>();
    const char* hash = entry["sha256"].as<const char*>();
    if (!isSafePackagePath(path) || !isLowerSha256(hash) || !entry["size"].is<uint32_t>()) {
      sendError(sequence, "BAD_FRAME", "manifest contains an invalid file path, size, or SHA-256");
      return;
    }
    totalBytes += entry["size"].as<uint32_t>();
    if (totalBytes > UINT32_MAX) {
      sendError(sequence, "NO_SPACE", "package exceeds the supported flash file size");
      return;
    }
  }

  const String incomingSlotPath = makeSlotPath(id, version);
  ActivePackageInfo activePackage;
  String activeSlotPath;
  if (getActivePackageInfo(activePackage) == ActivePackageStatus::Ready) {
    activeSlotPath = activePackage.directory;
  }
  if (incomingSlotPath == activeSlotPath) {
    sendError(sequence, "BAD_STATE",
              "this package version is already the active package");
    return;
  }

  if (!clearSelectedStudent()) {
    sendError(sequence, "CLEANUP",
              "could not clear the previous student selection from flash storage");
    return;
  }
  if ((LittleFS.exists(ACTIVE_RECORD_PATH_0) &&
       !LittleFS.remove(ACTIVE_RECORD_PATH_0)) ||
      (LittleFS.exists(ACTIVE_RECORD_PATH_1) &&
       !LittleFS.remove(ACTIVE_RECORD_PATH_1))) {
    refreshActiveRecord();
    sendError(sequence, "CLEANUP",
              "could not clear the previous active-package record");
    return;
  }
  refreshActiveRecord();
  if (!cleanupOldPackageSlots(String())) {
    sendError(sequence, "CLEANUP",
              "could not remove previous packages from flash storage");
    return;
  }
  if (!removeTree(STAGING_ROOT)) {
    sendError(sequence, "CLEANUP",
              "could not remove interrupted staging packages from flash storage");
    return;
  }

  const uint64_t freeBytes =
    LittleFS.totalBytes() > LittleFS.usedBytes()
      ? LittleFS.totalBytes() - LittleFS.usedBytes()
      : 0;
  if (totalBytes > freeBytes) {
    sendError(sequence, "NO_SPACE",
              "package does not fit in ESP32 flash storage even after removing previous packages");
    return;
  }

  packageManifest.set(manifest);
  packageId = id;
  packageVersion = version;
  stagingPath = String(STAGING_ROOT) + "/" + makePackageFolder(id, version);
  finalSlotPath = incomingSlotPath;
  if (!ensureDirectory(STAGING_ROOT) || !ensureDirectory(stagingPath) ||
      !ensureDirectory(SLOTS_ROOT)) {
    clearTransferState();
    sendError(sequence, "NO_SPACE", "could not create the package staging directory in ESP32 flash storage");
    return;
  }

  const size_t fileCount = packageManifest["files"].as<JsonArrayConst>().size();
  verifiedFiles.assign(fileCount, false);
  uint8_t* manifestBuffer = frameBuffer + FRAME_HEADER_SIZE;
  const size_t manifestBufferSize = FRAME_BUFFER_SIZE - FRAME_HEADER_SIZE - 4U;
  const size_t manifestLength = serializeJson(
    packageManifest, manifestBuffer, manifestBufferSize);
  if (manifestLength == 0 || manifestLength >= manifestBufferSize ||
      !writeFile(stagingPath + "/manifest.json", manifestBuffer, manifestLength)) {
    clearTransferState();
    removeTree(stagingPath);
    sendError(sequence, "NO_SPACE", "could not save manifest.json to ESP32 flash storage");
    return;
  }
  transferActive = true;
  sendAck(sequence);
}

static void beginFile(uint16_t sequence, const uint8_t* payload, size_t length) {
  if (!transferActive || fileOpen) {
    sendError(sequence, "BAD_STATE", "FILE_BEGIN is not valid in the current transfer state");
    return;
  }
  JsonDocument request;
  if (deserializeJson(request, payload, length)) {
    sendError(sequence, "BAD_FRAME", "invalid FILE_BEGIN JSON");
    return;
  }
  const char* path = request["path"].as<const char*>();
  const char* hash = request["sha256"].as<const char*>();
  if (!isSafePackagePath(path) || !isLowerSha256(hash) || !request["size"].is<uint32_t>()) {
    sendError(sequence, "BAD_FRAME", "FILE_BEGIN contains an invalid path, size, or SHA-256");
    return;
  }

  size_t index = 0;
  JsonObjectConst expected;
  if (!findManifestFile(path, index, expected)) {
    sendError(sequence, "BAD_STATE", "file is not listed in the package manifest");
    return;
  }
  if (index >= verifiedFiles.size() || verifiedFiles[index]) {
    sendError(sequence, "BAD_STATE", "file was already received or has an invalid manifest index");
    return;
  }
  if (request["size"].as<uint32_t>() != expected["size"].as<uint32_t>() ||
      strcmp(hash, expected["sha256"].as<const char*>()) != 0) {
    sendError(sequence, "BAD_STATE", "FILE_BEGIN does not match the manifest");
    return;
  }

  currentFilePath = path;
  currentFileSize = request["size"].as<uint32_t>();
  currentFileBytes = 0;
  currentFileIndex = index;
  expectedFileHash = hash;
  const String target = stagingPath + "/" + currentFilePath;
  if (!ensureParentDirectory(target)) {
    sendError(sequence, "NO_SPACE", "could not create a file directory in ESP32 flash storage");
    return;
  }
  if (LittleFS.exists(target) && !LittleFS.remove(target)) {
    sendError(sequence, "NO_SPACE", "could not clear an old staging file");
    return;
  }
  currentFile = LittleFS.open(target, FILE_WRITE);
  if (!currentFile) {
    sendError(sequence, "NO_SPACE", "could not open a staging file in ESP32 flash storage");
    return;
  }
  fileOpen = true;
  mbedtls_sha256_init(&receiveSha256);
  if (mbedtls_sha256_starts(&receiveSha256, 0) != 0) {
    closeCurrentFile();
    sendError(sequence, "UNSUPPORTED", "SHA-256 initialization failed");
    return;
  }
  receiveSha256Started = true;
  sendAck(sequence);
}

static void receiveChunk(uint16_t sequence, const uint8_t* payload, size_t length) {
  if (!transferActive || !fileOpen || length < 5 || length > MAX_CHUNK + 4) {
    sendError(sequence, "BAD_STATE", "CHUNK is not valid in the current transfer state");
    return;
  }
  const uint32_t offset = readU32(payload);
  const size_t chunkLength = length - 4;
  if (offset != currentFileBytes || chunkLength > currentFileSize - currentFileBytes) {
    sendError(sequence, "BAD_STATE", "CHUNK offset or size is invalid");
    return;
  }
  const size_t written = currentFile.write(payload + 4, chunkLength);
  if (written != chunkLength || mbedtls_sha256_update(&receiveSha256, payload + 4, chunkLength) != 0) {
    sendError(sequence, "NO_SPACE", "ESP32 flash write failed while receiving a file");
    return;
  }
  currentFileBytes += static_cast<uint32_t>(chunkLength);
  sendAck(sequence);
}

static bool hashFile(const String& path, uint8_t output[32], uint32_t& actualSize) {
  fs::File file = LittleFS.open(path, FILE_READ);
  if (!file || file.isDirectory()) {
    file.close();
    return false;
  }
  actualSize = static_cast<uint32_t>(file.size());
  mbedtls_sha256_context context;
  mbedtls_sha256_init(&context);
  bool ok = mbedtls_sha256_starts(&context, 0) == 0;
  uint8_t buffer[MAX_CHUNK];
  while (ok && file.available()) {
    const int count = file.read(buffer, sizeof(buffer));
    if (count <= 0 || mbedtls_sha256_update(&context, buffer, static_cast<size_t>(count)) != 0) {
      ok = false;
    }
  }
  if (ok) {
    ok = mbedtls_sha256_finish(&context, output) == 0;
  }
  mbedtls_sha256_free(&context);
  file.close();
  return ok;
}

static void fileEnd(uint16_t sequence, const uint8_t* payload, size_t length) {
  if (!transferActive || !fileOpen) {
    sendError(sequence, "BAD_STATE", "FILE_END is not valid in the current transfer state");
    return;
  }
  JsonDocument request;
  if (deserializeJson(request, payload, length)) {
    sendError(sequence, "BAD_FRAME", "invalid FILE_END JSON");
    return;
  }
  const char* path = request["path"].as<const char*>();
  if (!path || currentFilePath != path) {
    sendError(sequence, "BAD_STATE", "FILE_END path does not match the open file");
    return;
  }

  currentFile.flush();
  const uint32_t sizeBeforeClose = static_cast<uint32_t>(currentFile.size());
  currentFile.close();
  fileOpen = false;
  uint8_t receivedHash[32] = {};
  const bool hashFinished = receiveSha256Started &&
                            mbedtls_sha256_finish(&receiveSha256, receivedHash) == 0;
  mbedtls_sha256_free(&receiveSha256);
  receiveSha256Started = false;

  const String target = stagingPath + "/" + currentFilePath;
  uint8_t diskHash[32] = {};
  uint32_t diskSize = 0;
  const bool diskReadable = hashFile(target, diskHash, diskSize);
  char receivedHashText[65];
  char diskHashText[65];
  for (size_t i = 0; i < sizeof(diskHash); ++i) {
    snprintf(receivedHashText + i * 2, 3, "%02x", receivedHash[i]);
    snprintf(diskHashText + i * 2, 3, "%02x", diskHash[i]);
  }
  receivedHashText[64] = '\0';
  diskHashText[64] = '\0';

  const bool valid = hashFinished && diskReadable &&
                     currentFileBytes == currentFileSize &&
                     sizeBeforeClose == currentFileSize &&
                     diskSize == currentFileSize &&
                     expectedFileHash == receivedHashText &&
                     expectedFileHash == diskHashText;
  if (!valid) {
    sendError(sequence, "HASH_MISMATCH", String("size or SHA-256 mismatch for ") + currentFilePath);
    currentFilePath = "";
    expectedFileHash = "";
    return;
  }

  if (currentFileIndex >= verifiedFiles.size()) {
    sendError(sequence, "BAD_STATE", "verified file index is out of range");
    return;
  }
  verifiedFiles[currentFileIndex] = true;
  currentFilePath = "";
  expectedFileHash = "";
  currentFileSize = 0;
  currentFileBytes = 0;
  sendAck(sequence);
}

static void commitPackage(uint16_t sequence) {
  if (!transferActive || fileOpen) {
    sendError(sequence, "BAD_STATE", "PKG_COMMIT is not valid in the current transfer state");
    return;
  }
  for (size_t i = 0; i < verifiedFiles.size(); ++i) {
    if (!verifiedFiles[i]) {
      sendError(sequence, "INCOMPLETE", "one or more manifest files have not been verified");
      return;
    }
  }
  if (LittleFS.exists(finalSlotPath) || !LittleFS.rename(stagingPath, finalSlotPath)) {
    sendError(sequence, "NO_SPACE", "could not install the verified package slot in ESP32 flash storage");
    return;
  }
  const String committedPath = finalSlotPath;
  if (!clearSelectedStudent()) {
    removeTree(committedPath);
    sendError(sequence, "NO_SPACE",
              "could not clear the previous student selection in ESP32 flash storage");
    return;
  }
  if (!saveActiveRecord(packageId.c_str(), packageVersion)) {
    removeTree(committedPath);
    sendError(sequence, "NO_SPACE", "could not persist the active-package record in ESP32 flash storage");
    return;
  }
  if (!cleanupOldPackageSlots(committedPath)) {
    clearTransferState();
    sendError(sequence, "CLEANUP",
              "new package is active, but older package files could not all be removed");
    return;
  }
  clearTransferState();
  sendAck(sequence);
}

static bool readResultsAckOffset(uint32_t resultsSize, uint32_t& offset) {
  offset = 0;
  if (!LittleFS.exists(RESULTS_ACK_PATH)) {
    return true;
  }
  fs::File file = LittleFS.open(RESULTS_ACK_PATH, FILE_READ);
  if (!file) {
    return false;
  }
  char valueText[16] = {};
  const size_t length = file.read(
    reinterpret_cast<uint8_t*>(valueText), sizeof(valueText) - 1);
  file.close();
  if (length == 0 || length >= sizeof(valueText) - 1) {
    Serial.println("Invalid results acknowledgement marker; replaying saved results");
    return true;
  }
  uint64_t value = 0;
  for (size_t i = 0; i < length; ++i) {
    if (valueText[i] < '0' || valueText[i] > '9') {
      Serial.println("Invalid results acknowledgement marker; replaying saved results");
      return true;
    }
    value = value * 10 + static_cast<uint8_t>(valueText[i] - '0');
    if (value > resultsSize) {
      Serial.println("Results acknowledgement marker is past end; replaying saved results");
      return true;
    }
  }
  offset = static_cast<uint32_t>(value);
  return true;
}

static bool writeResultsAckOffset(uint32_t offset) {
  char valueText[16];
  const int length = snprintf(valueText, sizeof(valueText), "%lu",
                              static_cast<unsigned long>(offset));
  return length > 0 && static_cast<size_t>(length) < sizeof(valueText) &&
         writeFile(RESULTS_ACK_PATH,
                   reinterpret_cast<const uint8_t*>(valueText),
                   static_cast<size_t>(length));
}

static bool appendExerciseResult(const char* exerciseId, const char* moduleId,
                                 uint8_t selectedAnswer, int correctAnswer,
                                 uint32_t maxPoints) {
  if (!storageAvailable || !selectedStudentValid ||
      !isHexId(exerciseId, "EX-") || !isHexId(moduleId, "MOD-") ||
      selectedAnswer > 3 || correctAnswer < 0 || correctAnswer > 3 ||
      maxPoints == 0) {
    return false;
  }
  ActivePackageInfo activePackage;
  if (getActivePackageInfo(activePackage) != ActivePackageStatus::Ready) {
    return false;
  }
  const uint32_t chipId = static_cast<uint32_t>(ESP.getEfuseMac());
  char deviceId[13];
  snprintf(deviceId, sizeof(deviceId), "BOX-%08lX",
           static_cast<unsigned long>(chipId));
  char resultId[32];
  snprintf(resultId, sizeof(resultId), "RES-%08lX-%08lX-%04X",
           static_cast<unsigned long>(chipId),
           static_cast<unsigned long>(esp_random()),
           static_cast<unsigned int>(++resultSequence));

  char completedAt[25] = "1970-01-01T00:00:00Z";
  bool timeTrusted = false;
  const time_t currentTime = time(nullptr);
  struct tm utcTime;
  if (currentTime >= 1735689600 && gmtime_r(&currentTime, &utcTime) &&
      strftime(completedAt, sizeof(completedAt), "%Y-%m-%dT%H:%M:%SZ",
               &utcTime) > 0) {
    timeTrusted = true;
  }

  JsonDocument result;
  result["schema_version"] = 1;
  result["result_id"] = resultId;
  result["device_id"] = deviceId;
  result["student_id"] = selectedStudentId;
  result["exercise_id"] = exerciseId;
  result["module_id"] = moduleId;
  result["package_id"] = activePackage.packageId;
  result["selected_answer"] = selectedAnswer;
  result["correct_answer"] = correctAnswer;
  result["score"] = selectedAnswer == correctAnswer ? maxPoints : 0;
  result["max_points"] = maxPoints;
  result["attempt"] = 1;
  result["completed_at"] = completedAt;
  result["time_trusted"] = timeTrusted;

  char line[1024];
  size_t lineLength = serializeJson(result, line, sizeof(line));
  if (lineLength == 0 || lineLength + 1 >= sizeof(line)) {
    return false;
  }
  line[lineLength++] = '\n';
  const uint64_t total = LittleFS.totalBytes();
  const uint64_t used = LittleFS.usedBytes();
  if (total <= used || lineLength > total - used) {
    return false;
  }
  fs::File file = LittleFS.open(RESULTS_PATH, FILE_APPEND);
  if (!file) {
    return false;
  }
  const size_t written =
    file.write(reinterpret_cast<const uint8_t*>(line), lineLength);
  file.flush();
  file.close();
  return written == lineLength;
}

static void pullResults(uint16_t sequence, const uint8_t* payload, size_t length) {
  if (!storageAvailable) {
    sendError(sequence, "UNSUPPORTED", "ESP32 flash storage is unavailable");
    return;
  }
  JsonDocument request;
  if (deserializeJson(request, payload, length) || !request["offset"].is<uint32_t>()) {
    sendError(sequence, "BAD_FRAME", "RESULTS_PULL requires a numeric offset");
    return;
  }
  fs::File results = LittleFS.open(RESULTS_PATH, FILE_READ);
  if (LittleFS.exists(RESULTS_PATH) && !results) {
    sendError(sequence, "BAD_STATE",
              "could not open results.jsonl in ESP32 flash storage");
    return;
  }
  const uint32_t resultsSize = results ? static_cast<uint32_t>(results.size()) : 0;
  const uint32_t offset = request["offset"].as<uint32_t>();
  uint32_t base = 0;
  if (!readResultsAckOffset(resultsSize, base)) {
    results.close();
    sendError(sequence, "BAD_STATE",
              "could not read the results acknowledgement marker");
    return;
  }
  if (offset > resultsSize - base) {
    results.close();
    sendError(sequence, "BAD_STATE", "RESULTS_PULL offset is past end of results");
    return;
  }
  const uint32_t remaining = resultsSize - base - offset;
  const uint32_t count = remaining < 4000 ? remaining : 4000;
  uint8_t* response = frameBuffer + FRAME_HEADER_SIZE;
  response[0] = (base + offset + count >= resultsSize) ? 1 : 0;
  if (count && (!results || !results.seek(base + offset) ||
                results.read(response + 1, count) != count)) {
    results.close();
    sendError(sequence, "BAD_STATE", "could not read results.jsonl from ESP32 flash storage");
    return;
  }
  results.close();
  sendFrame(MSG_RESULTS_DATA, sequence, response, count + 1);
}

static void acknowledgeResults(uint16_t sequence, const uint8_t* payload, size_t length) {
  if (!storageAvailable) {
    sendError(sequence, "UNSUPPORTED", "ESP32 flash storage is unavailable");
    return;
  }
  JsonDocument request;
  if (deserializeJson(request, payload, length) || !request["offset"].is<uint32_t>()) {
    sendError(sequence, "BAD_FRAME", "RESULTS_ACK requires a numeric offset");
    return;
  }
  fs::File results = LittleFS.open(RESULTS_PATH, FILE_READ);
  if (LittleFS.exists(RESULTS_PATH) && !results) {
    sendError(sequence, "BAD_STATE",
              "could not open results.jsonl in ESP32 flash storage");
    return;
  }
  const uint32_t resultsSize = results ? static_cast<uint32_t>(results.size()) : 0;
  results.close();
  uint32_t base = 0;
  if (!readResultsAckOffset(resultsSize, base)) {
    sendError(sequence, "BAD_STATE",
              "could not read the results acknowledgement marker");
    return;
  }
  const uint32_t offset = request["offset"].as<uint32_t>();
  if (offset > resultsSize - base) {
    sendError(sequence, "BAD_STATE",
              "RESULTS_ACK offset is past end of un-exported results");
    return;
  }
  const uint32_t acknowledgedThrough = base + offset;
  if (acknowledgedThrough == resultsSize) {
    // The portal only acknowledges after its database import succeeds.
    // Remove the marker first so an interrupted cleanup replays duplicates,
    // which the portal safely ignores by result_id.
    if (LittleFS.exists(RESULTS_ACK_PATH) &&
        !LittleFS.remove(RESULTS_ACK_PATH)) {
      sendError(sequence, "CLEANUP",
                "could not clear the results acknowledgement marker");
      return;
    }
    if (LittleFS.exists(RESULTS_PATH) && !LittleFS.remove(RESULTS_PATH)) {
      sendError(sequence, "CLEANUP",
                "could not remove acknowledged results from flash storage");
      return;
    }
  } else if (!writeResultsAckOffset(acknowledgedThrough)) {
    sendError(sequence, "NO_SPACE",
              "could not persist the results acknowledgement marker");
    return;
  }
  sendAck(sequence);
}

static void processFrame() {
  const uint8_t messageType = frameBuffer[2];
  const uint16_t sequence = static_cast<uint16_t>((frameBuffer[3] << 8) | frameBuffer[4]);
  const uint32_t payloadLength = readU32(frameBuffer + 5);
  const uint32_t suppliedCrc = readU32(frameBuffer + FRAME_HEADER_SIZE + payloadLength);
  const uint32_t calculatedCrc = crc32(frameBuffer + 2, FRAME_HEADER_SIZE - 2 + payloadLength);
  if (suppliedCrc != calculatedCrc) {
    sendError(sequence, "BAD_FRAME", "frame CRC-32 mismatch");
    return;
  }
  const uint8_t* payload = frameBuffer + FRAME_HEADER_SIZE;

  switch (messageType) {
    case MSG_HELLO:
      sendHello(sequence, payload, payloadLength);
      break;
    case MSG_PKG_BEGIN:
      beginPackage(sequence, payload, payloadLength);
      break;
    case MSG_FILE_BEGIN:
      beginFile(sequence, payload, payloadLength);
      break;
    case MSG_CHUNK:
      receiveChunk(sequence, payload, payloadLength);
      break;
    case MSG_FILE_END:
      fileEnd(sequence, payload, payloadLength);
      break;
    case MSG_PKG_COMMIT:
      if (payloadLength != 0) {
        sendError(sequence, "BAD_FRAME", "PKG_COMMIT payload must be empty");
      } else {
        commitPackage(sequence);
      }
      break;
    case MSG_PKG_ABORT:
      if (!abortTransfer()) {
        sendError(sequence, "BAD_STATE", "could not remove the staging package");
      } else {
        sendAck(sequence);
      }
      break;
    case MSG_RESULTS_PULL:
      pullResults(sequence, payload, payloadLength);
      break;
    case MSG_RESULTS_ACK:
      acknowledgeResults(sequence, payload, payloadLength);
      break;
    case MSG_STUDENT_SELECT:
      selectStudent(sequence, payload, payloadLength);
      break;
    default:
      sendError(sequence, "UNSUPPORTED", "message type is not supported");
      break;
  }
}

static void resetFrame() {
  frameLength = 0;
  expectedFrameLength = 0;
}

static void consumeSerial() {
  uint16_t bytesThisLoop = 0;
  while (Serial.available() > 0 && bytesThisLoop < 512) {
    const int value = Serial.read();
    if (value < 0) {
      break;
    }
    ++bytesThisLoop;
    lastSerialByteAt = millis();
    const uint8_t byteValue = static_cast<uint8_t>(value);

    if (frameLength == 0) {
      if (byteValue == MAGIC_0) {
        frameBuffer[frameLength++] = byteValue;
      }
      continue;
    }
    if (frameLength == 1 && byteValue != MAGIC_1) {
      if (byteValue == MAGIC_0) {
        frameBuffer[0] = MAGIC_0;
        frameLength = 1;
      } else {
        resetFrame();
      }
      continue;
    }

    frameBuffer[frameLength++] = byteValue;
    if (frameLength == FRAME_HEADER_SIZE) {
      const uint32_t payloadLength = readU32(frameBuffer + 5);
      if (payloadLength > MAX_PAYLOAD) {
        const uint16_t sequence = static_cast<uint16_t>((frameBuffer[3] << 8) | frameBuffer[4]);
        sendError(sequence, "BAD_FRAME", "frame payload exceeds protocol limit");
        resetFrame();
        continue;
      }
      expectedFrameLength = FRAME_HEADER_SIZE + payloadLength + 4;
    }
    if (expectedFrameLength && frameLength == expectedFrameLength) {
      processFrame();
      resetFrame();
    }
    if (frameLength >= FRAME_BUFFER_SIZE) {
      resetFrame();
    }
  }

  if (frameLength && millis() - lastSerialByteAt > SERIAL_FRAME_TIMEOUT_MS) {
    const uint16_t sequence = frameLength >= 5 ?
      static_cast<uint16_t>((frameBuffer[3] << 8) | frameBuffer[4]) : 0;
    sendError(sequence, "BAD_FRAME", "serial frame timed out before completion");
    resetFrame();
  }
}

void begin() {
  storageAvailable = LittleFS.begin(true);
  if (!storageAvailable) {
    return;
  }
  if (!ensureDirectory(PACKAGE_ROOT) || !ensureDirectory(SLOTS_ROOT)) {
    storageAvailable = false;
    return;
  }
  refreshActiveRecord();
  restoreSelectedStudent();
  if (LittleFS.exists(STAGING_ROOT)) {
    removeTree(STAGING_ROOT);
  }
}

void poll() {
  consumeSerial();
}

}  // namespace DimaUsbReceiver
