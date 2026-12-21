#pragma once

#include "usb_package_receiver.h"

#include <ArduinoJson.h>
#include <FS.h>
#include <LittleFS.h>

#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <vector>

namespace DimaActivePackageReader {

static const size_t MAX_MANIFEST_FILE_SIZE = 16U * 1024U;

enum class ErrorCode : uint8_t {
  None,
  StorageUnavailable,
  NoActivePackage,
  ManifestOpen,
  ManifestTooLarge,
  ManifestParse,
  ManifestInvalid,
  ModulePathInvalid,
  ModuleNotListed,
  ModuleOpen,
  ModuleParse,
  ModuleInvalid,
  ExerciseInvalid
};

struct ModuleSummary {
  char moduleId[13] = {};
  char subject[16] = {};
  char title[321] = {};
  char arabicTitleBitmap[241] = {};
  uint32_t arabicTitleBitmapOffset = 0;
  uint8_t grade = 0;
  size_t exercisesParsed = 0;
  size_t unsupportedExercises = 0;
  size_t invalidExercises = 0;
  bool parsed = false;
  ErrorCode error = ErrorCode::None;
  const char* errorMessage = nullptr;
};

struct ReadReport {
  char packageId[13] = {};
  uint32_t packageVersion = 0;
  size_t moduleCount = 0;
  size_t modulesParsed = 0;
  size_t exercisesParsed = 0;
  size_t unsupportedExercises = 0;
  size_t invalidExercises = 0;
  size_t errorCount = 0;
  ErrorCode firstError = ErrorCode::None;
  const char* firstErrorMessage = nullptr;
  std::vector<ModuleSummary> modules;
};

struct ExerciseView {
  const ModuleSummary* module;
  const char* exerciseId;
  const char* question;
  const char* type;
  const char* moduleTitleBitmap;
  uint32_t moduleTitleBitmapOffset;
  const char* questionBitmap;
  uint32_t questionBitmapOffset;
  JsonArrayConst options;
  JsonArrayConst optionBitmaps;
  int correctAnswer;
  uint32_t points;
};

// Exercise views are valid only for the duration of the callback. Return true to stop reading.
typedef bool (*ExerciseVisitor)(const ExerciseView& exercise, void* context);

static void recordError(ReadReport& report, ErrorCode code, const char* message) {
  ++report.errorCount;
  if (report.firstError == ErrorCode::None) {
    report.firstError = code;
    report.firstErrorMessage = message;
  }
}

static bool copyText(JsonVariantConst value, char* destination, size_t capacity) {
  if (!destination || capacity == 0 || !value.is<const char*>()) {
    return false;
  }
  const char* source = value.as<const char*>();
  const size_t length = strlen(source);
  if (length == 0 || length >= capacity) {
    return false;
  }
  memcpy(destination, source, length + 1);
  return true;
}

static const char* boundedText(JsonVariantConst value, size_t maximumLength) {
  if (!value.is<const char*>()) {
    return nullptr;
  }
  const char* text = value.as<const char*>();
  const uint8_t* current = reinterpret_cast<const uint8_t*>(text);
  size_t characterCount = 0;
  while (*current) {
    size_t sequenceLength = 0;
    if (*current <= 0x7F) {
      sequenceLength = 1;
    } else if (*current >= 0xC2 && *current <= 0xDF) {
      sequenceLength = 2;
    } else if (*current >= 0xE0 && *current <= 0xEF) {
      sequenceLength = 3;
    } else if (*current >= 0xF0 && *current <= 0xF4) {
      sequenceLength = 4;
    } else {
      return nullptr;
    }

    for (size_t i = 1; i < sequenceLength; ++i) {
      if ((current[i] & 0xC0) != 0x80) {
        return nullptr;
      }
    }
    if ((sequenceLength == 3 &&
         ((*current == 0xE0 && current[1] < 0xA0) ||
          (*current == 0xED && current[1] >= 0xA0))) ||
        (sequenceLength == 4 &&
         ((*current == 0xF0 && current[1] < 0x90) ||
          (*current == 0xF4 && current[1] > 0x8F)))) {
      return nullptr;
    }

    current += sequenceLength;
    if (++characterCount > maximumLength) {
      return nullptr;
    }
  }
  return characterCount > 0 ? text : nullptr;
}

static bool isHexId(const char* value, const char* prefix) {
  const size_t prefixLength = strlen(prefix);
  if (!value || strncmp(value, prefix, prefixLength) != 0 ||
      strlen(value) != prefixLength + 8) {
    return false;
  }
  for (size_t i = prefixLength; i < prefixLength + 8; ++i) {
    if (!((value[i] >= '0' && value[i] <= '9') ||
          (value[i] >= 'A' && value[i] <= 'F'))) {
      return false;
    }
  }
  return true;
}

static bool isSupportedSubject(const char* subject) {
  return subject &&
         (strcmp(subject, "arabic") == 0 ||
          strcmp(subject, "french") == 0 ||
          strcmp(subject, "mathematics") == 0 ||
          strcmp(subject, "science") == 0 ||
          strcmp(subject, "english") == 0);
}

static bool isSafeModulePath(const char* path) {
  static const char prefix[] = "content/subjects/";
  static const char suffix[] = "/module.json";
  if (!path || !path[0] || path[0] == '/' || path[0] == '\\' ||
      strlen(path) > 240 || strncmp(path, prefix, sizeof(prefix) - 1) != 0) {
    return false;
  }

  const size_t length = strlen(path);
  const size_t suffixLength = sizeof(suffix) - 1;
  if (length <= suffixLength ||
      strcmp(path + length - suffixLength, suffix) != 0) {
    return false;
  }

  const char* segmentStart = path;
  size_t segmentLength = 0;
  for (const char* current = path; *current; ++current) {
    const char c = *current;
    if (c == '/') {
      if (segmentLength == 0 ||
          (segmentLength == 1 && segmentStart[0] == '.') ||
          (segmentLength == 2 && segmentStart[0] == '.' &&
           segmentStart[1] == '.')) {
        return false;
      }
      segmentStart = current + 1;
      segmentLength = 0;
      continue;
    }
    if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
          (c >= '0' && c <= '9') || c == '_' || c == '-' ||
          c == '.' || c == ' ')) {
      return false;
    }
    ++segmentLength;
  }
  return segmentLength > 0 &&
         !(segmentLength == 1 && segmentStart[0] == '.') &&
         !(segmentLength == 2 && segmentStart[0] == '.' &&
           segmentStart[1] == '.');
}

static bool isSafeTextBitmapPath(const char* path) {
  static const char prefix[] = "content/text/";
  static const char suffix[] = ".abm";
  if (!path || strncmp(path, prefix, sizeof(prefix) - 1) != 0 ||
      !DimaUsbReceiver::isSafePackagePath(path)) {
    return false;
  }
  const size_t length = strlen(path);
  const size_t suffixLength = sizeof(suffix) - 1;
  return length > suffixLength &&
         strcmp(path + length - suffixLength, suffix) == 0;
}

static bool isListedModule(const JsonArrayConst& files, const char* path,
                           size_t actualSize) {
  for (JsonObjectConst entry : files) {
    const char* listedPath = entry["path"].as<const char*>();
    const char* kind = entry["kind"].as<const char*>();
    if (listedPath && kind && strcmp(listedPath, path) == 0 &&
        strcmp(kind, "module") == 0 &&
        entry["size"].is<uint32_t>() &&
        entry["size"].as<uint32_t>() == actualSize) {
      return true;
    }
  }
  return false;
}

static void recordModuleError(ReadReport& report, ModuleSummary& module,
                             ErrorCode code, const char* message) {
  module.error = code;
  if (!module.errorMessage) {
    module.errorMessage = message;
  }
  recordError(report, code, message);
}

static void recordExerciseError(ReadReport& report, ModuleSummary& module,
                                const char* message) {
  ++module.invalidExercises;
  ++report.invalidExercises;
  module.error = ErrorCode::ExerciseInvalid;
  if (!module.errorMessage) {
    module.errorMessage = message;
  }
  recordError(report, ErrorCode::ExerciseInvalid, message);
}

static bool parseModuleFile(fs::File& moduleFile,
                            const char* expectedModuleId,
                            const char* expectedSubject,
                            const char* expectedTitle,
                            uint8_t expectedGrade,
                            ModuleSummary& summary,
                            ReadReport& report,
                            ExerciseVisitor visitor,
                            void* context,
                            bool& stopReading) {
  JsonDocument moduleDocument;
  const DeserializationError parseError = deserializeJson(moduleDocument, moduleFile);
  moduleFile.close();
  if (parseError) {
    recordModuleError(
      report, summary, ErrorCode::ModuleParse,
      parseError == DeserializationError::NoMemory
        ? "not enough heap to parse module JSON"
        : "module JSON parsing failed");
    return false;
  }
  if (!moduleDocument.is<JsonObjectConst>() ||
      moduleDocument["schema_version"].as<uint8_t>() != 1) {
    recordModuleError(report, summary, ErrorCode::ModuleInvalid,
                      "module JSON has an unsupported schema");
    return false;
  }

  const char* moduleId = moduleDocument["module_id"].as<const char*>();
  const char* subject = moduleDocument["subject"].as<const char*>();
  const char* title = boundedText(moduleDocument["title"], 80);
  const uint32_t grade = moduleDocument["grade"].as<uint32_t>();
  const JsonObjectConst moduleObject = moduleDocument.as<JsonObjectConst>();
  const JsonObjectConst moduleArabicRender =
    moduleObject["arabic_render"].as<JsonObjectConst>();
  const JsonObjectConst titleBitmapRef =
    moduleArabicRender["title"].as<JsonObjectConst>();
  const char* moduleTitleBitmap = titleBitmapRef["file"].as<const char*>();
  const JsonVariantConst moduleTitleBitmapOffsetValue =
    titleBitmapRef["offset"];
  const bool hasModuleArabicRender =
    moduleObject.containsKey("arabic_render");
  JsonArrayConst exercises = moduleDocument["exercises"].as<JsonArrayConst>();
  if (!isHexId(moduleId, "MOD-") || !subject || !isSupportedSubject(subject) ||
      !title || grade < 1 || grade > 6 || exercises.isNull() ||
      (hasModuleArabicRender &&
       (!isSafeTextBitmapPath(moduleTitleBitmap) ||
        !moduleTitleBitmapOffsetValue.is<uint32_t>())) ||
      strcmp(moduleId, expectedModuleId) != 0 ||
      strcmp(subject, expectedSubject) != 0 ||
      strcmp(title, expectedTitle) != 0 ||
      grade != expectedGrade) {
    recordModuleError(report, summary, ErrorCode::ModuleInvalid,
                      "module fields do not match the manifest or schema");
    return false;
  }
  if (hasModuleArabicRender &&
      !copyText(titleBitmapRef["file"], summary.arabicTitleBitmap,
                sizeof(summary.arabicTitleBitmap))) {
    recordModuleError(report, summary, ErrorCode::ModuleInvalid,
                      "module Arabic title bitmap path is invalid");
    return false;
  }
  if (hasModuleArabicRender) {
    summary.arabicTitleBitmapOffset =
      moduleTitleBitmapOffsetValue.as<uint32_t>();
  }

  for (JsonObjectConst exercise : exercises) {
    const char* type = exercise["type"].as<const char*>();
    if (!type) {
      recordExerciseError(report, summary, "exercise is missing its type");
      continue;
    }
    if (strcmp(type, "mcq_single") != 0) {
      ++summary.unsupportedExercises;
      ++report.unsupportedExercises;
      continue;
    }

    const char* exerciseId = exercise["exercise_id"].as<const char*>();
    const char* question = boundedText(exercise["question"], 300);
    JsonArrayConst options = exercise["options"].as<JsonArrayConst>();
    const bool hasExerciseArabicRender =
      exercise.containsKey("arabic_render");
    const JsonObjectConst exerciseArabicRender =
      exercise["arabic_render"].as<JsonObjectConst>();
    const JsonObjectConst questionBitmapRef =
      exerciseArabicRender["question"].as<JsonObjectConst>();
    const char* questionBitmap =
      questionBitmapRef["file"].as<const char*>();
    const JsonVariantConst questionBitmapOffsetValue =
      questionBitmapRef["offset"];
    JsonArrayConst optionBitmaps =
      exerciseArabicRender["options"].as<JsonArrayConst>();
    const JsonVariantConst answerValue = exercise["correct_answer"];
    const JsonVariantConst pointsValue = exercise["points"];
    const uint32_t points = pointsValue.as<uint32_t>();
    if (!isHexId(exerciseId, "EX-") || !question || options.isNull() ||
        options.size() < 2 || options.size() > 4 ||
        !answerValue.is<int>() || !pointsValue.is<uint32_t>() || points == 0 ||
        (hasExerciseArabicRender &&
         (!isSafeTextBitmapPath(questionBitmap) ||
          !questionBitmapOffsetValue.is<uint32_t>() ||
          optionBitmaps.isNull() || optionBitmaps.size() != options.size()))) {
      recordExerciseError(
        report, summary, "mcq_single exercise has missing or invalid fields");
      continue;
    }

    const int correctAnswer = answerValue.as<int>();
    bool optionsValid = correctAnswer >= 0 &&
                        static_cast<size_t>(correctAnswer) < options.size();
    for (size_t optionIndex = 0; optionIndex < options.size(); ++optionIndex) {
      JsonObjectConst option = options[optionIndex];
      if (!boundedText(option["text"], 80)) {
        optionsValid = false;
        break;
      }
      if (hasExerciseArabicRender) {
        JsonObjectConst optionBitmapRef =
          optionBitmaps[optionIndex].as<JsonObjectConst>();
        if (!isSafeTextBitmapPath(
              optionBitmapRef["file"].as<const char*>()) ||
            !optionBitmapRef["offset"].is<uint32_t>()) {
          optionsValid = false;
          break;
        }
      }
    }
    if (!optionsValid) {
      recordExerciseError(
        report, summary, "mcq_single exercise has invalid options or answer index");
      continue;
    }

    if (visitor) {
      const ExerciseView view = {
        &summary, exerciseId, question, type, summary.arabicTitleBitmap,
        summary.arabicTitleBitmapOffset, questionBitmap,
        hasExerciseArabicRender ? questionBitmapOffsetValue.as<uint32_t>() : 0,
        options, optionBitmaps, correctAnswer, points
      };
      stopReading = visitor(view, context);
    }
    ++summary.exercisesParsed;
    ++report.exercisesParsed;
    if (stopReading) {
      break;
    }
  }

  summary.parsed = true;
  ++report.modulesParsed;
  return true;
}

static bool readActivePackage(ReadReport& report,
                              ExerciseVisitor visitor = nullptr,
                              void* context = nullptr) {
  report = ReadReport{};

  DimaUsbReceiver::ActivePackageInfo activePackage;
  const DimaUsbReceiver::ActivePackageStatus activeStatus =
    DimaUsbReceiver::getActivePackageInfo(activePackage);
  if (activeStatus == DimaUsbReceiver::ActivePackageStatus::StorageUnavailable) {
    recordError(report, ErrorCode::StorageUnavailable, "ESP32 flash storage is unavailable");
    return false;
  }
  if (activeStatus == DimaUsbReceiver::ActivePackageStatus::NotFound) {
    recordError(report, ErrorCode::NoActivePackage, "no valid active package was found");
    return false;
  }

  memcpy(report.packageId, activePackage.packageId, sizeof(report.packageId));
  report.packageVersion = activePackage.packageVersion;

  String manifestPath = activePackage.directory;
  manifestPath += "/manifest.json";
  fs::File manifestFile = LittleFS.open(manifestPath, FILE_READ);
  if (!manifestFile || manifestFile.isDirectory()) {
    manifestFile.close();
    recordError(report, ErrorCode::ManifestOpen,
                "active package manifest could not be opened");
    return false;
  }
  if (manifestFile.size() > MAX_MANIFEST_FILE_SIZE) {
    manifestFile.close();
    recordError(report, ErrorCode::ManifestTooLarge,
                "active package manifest exceeds the reader limit");
    return false;
  }

  JsonDocument manifestDocument;
  const DeserializationError manifestError =
    deserializeJson(manifestDocument, manifestFile);
  manifestFile.close();
  if (manifestError) {
    recordError(
      report, ErrorCode::ManifestParse,
      manifestError == DeserializationError::NoMemory
        ? "not enough heap to parse manifest JSON"
        : "manifest JSON parsing failed");
    return false;
  }

  const char* manifestPackageId =
    manifestDocument["package_id"].as<const char*>();
  JsonArrayConst modules = manifestDocument["modules"].as<JsonArrayConst>();
  JsonArrayConst files = manifestDocument["files"].as<JsonArrayConst>();
  if (!manifestDocument.is<JsonObjectConst>() ||
      manifestDocument["schema_version"].as<uint8_t>() != 1 ||
      !manifestPackageId ||
      strcmp(manifestPackageId, activePackage.packageId) != 0 ||
      manifestDocument["package_version"].as<uint32_t>() !=
        activePackage.packageVersion ||
      modules.isNull() || files.isNull()) {
    recordError(report, ErrorCode::ManifestInvalid,
                "manifest fields do not match the active record or schema");
    return false;
  }

  report.moduleCount = modules.size();
  for (JsonObjectConst moduleEntry : modules) {
    ModuleSummary summary;
    const char* moduleId = moduleEntry["module_id"].as<const char*>();
    const char* subject = moduleEntry["subject"].as<const char*>();
    const char* title = boundedText(moduleEntry["title"], 80);
    const char* relativePath = moduleEntry["path"].as<const char*>();
    const uint32_t grade = moduleEntry["grade"].as<uint32_t>();
    if (!isHexId(moduleId, "MOD-") || !subject ||
        !isSupportedSubject(subject) || !title ||
        grade < 1 || grade > 6 ||
        !copyText(moduleEntry["module_id"], summary.moduleId,
                  sizeof(summary.moduleId)) ||
        !copyText(moduleEntry["subject"], summary.subject,
                  sizeof(summary.subject)) ||
        !copyText(moduleEntry["title"], summary.title,
                  sizeof(summary.title))) {
      recordModuleError(report, summary, ErrorCode::ManifestInvalid,
                        "manifest module entry has missing or invalid fields");
      report.modules.push_back(summary);
      continue;
    }
    summary.grade = static_cast<uint8_t>(grade);

    if (!isSafeModulePath(relativePath)) {
      recordModuleError(report, summary, ErrorCode::ModulePathInvalid,
                        "manifest contains an unsafe module path");
      report.modules.push_back(summary);
      continue;
    }

    String modulePath = activePackage.directory;
    modulePath += '/';
    modulePath += relativePath;
    fs::File moduleFile = LittleFS.open(modulePath, FILE_READ);
    if (!moduleFile || moduleFile.isDirectory()) {
      moduleFile.close();
      recordModuleError(report, summary, ErrorCode::ModuleOpen,
                        "module file could not be opened");
      report.modules.push_back(summary);
      continue;
    }
    const size_t moduleSize = moduleFile.size();
    if (!isListedModule(files, relativePath, moduleSize)) {
      moduleFile.close();
      recordModuleError(report, summary, ErrorCode::ModuleNotListed,
                        "module path or size does not match manifest files");
      report.modules.push_back(summary);
      continue;
    }

    bool stopReading = false;
    parseModuleFile(moduleFile, moduleId, subject,
                    title, summary.grade, summary, report, visitor, context,
                    stopReading);
    report.modules.push_back(summary);
    if (stopReading) {
      break;
    }
  }
  return report.errorCount == 0;
}

}  // namespace DimaActivePackageReader
