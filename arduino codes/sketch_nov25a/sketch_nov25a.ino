
#define BTN_OK    33
#define BTN_NEXT  4
#define BTN_HOME  25

#define DIMA_USE_EMBEDDED_CONTENT 0

#include "arabic_texts.h"
#include "logo.h"
#if DIMA_USE_EMBEDDED_CONTENT
#include "embedded_exercises.h"
#else
#include "usb_package_receiver.h"
#include "active_package_reader.h"
#endif
#include <TFT_eSPI.h>
#include "DFRobotDFPlayerMini.h"

TFT_eSPI tft = TFT_eSPI();
#if !DIMA_USE_EMBEDDED_CONTENT
DimaActivePackageReader::ReadReport activePackageReadReport;
#endif

#define SCREEN_W 480
#define SCREEN_H 320

// Couleurs Dima Lkodem
uint16_t ORANGE, TURQUOISE, BLUE;
uint16_t CORAL, VIOLET, CREAM, WHITE, DARK;

// Navigation
enum ScreenState {
  HOME_SCREEN,
  SUBJECT_MENU,
  SUBJECT_SCREEN,
  EXERCISE_SCREEN
};

ScreenState currentScreen = HOME_SCREEN;

int selectedSubject = 0;

static const size_t MODULE_TITLE_BUFFER_SIZE = 80U * 4U + 1U;
static const size_t QUESTION_BUFFER_SIZE = 300U * 4U + 1U;
static const size_t OPTION_BUFFER_SIZE = 80U * 4U + 1U;
static const size_t ARABIC_BITMAP_PATH_BUFFER_SIZE = 241U;

char currentModuleTitle[MODULE_TITLE_BUFFER_SIZE] = {};
char currentQuestion[QUESTION_BUFFER_SIZE] = {};
char currentOptions[4][OPTION_BUFFER_SIZE] = {};
char currentExerciseId[13] = {};
char currentModuleId[13] = {};
char currentArabicTitleBitmap[ARABIC_BITMAP_PATH_BUFFER_SIZE] = {};
char currentArabicQuestionBitmap[ARABIC_BITMAP_PATH_BUFFER_SIZE] = {};
char currentArabicOptionBitmaps[4][ARABIC_BITMAP_PATH_BUFFER_SIZE] = {};
uint32_t currentArabicTitleBitmapOffset = 0;
uint32_t currentArabicQuestionBitmapOffset = 0;
uint32_t currentArabicOptionBitmapOffsets[4] = {};
uint8_t currentOptionCount = 0;
uint8_t selectedOption = 0;
int currentOptionsY = 0;
int currentCorrectAnswer = -1;
uint32_t currentMaxPoints = 1;
size_t currentExerciseIndex = 0;
bool answerSubmitted = false;
bool answerWasCorrect = false;
bool currentResultSaved = false;
bool exerciseSequenceEnded = false;
bool subjectHasExercises = false;

// 5 matières
const char* subjectNames[] = {
  "",
  "",
  "Francais",
  "English",
  "Sciences"
};

const uint16_t subjectColors[] = {
  0, 0, 0, 0, 0
};

// Gestion des boutons
struct Button {
  uint8_t pin;
  int stableState;
  int lastReading;
  unsigned long lastChange;
};

Button btnOK   = {BTN_OK, HIGH, HIGH, 0};
Button btnNEXT = {BTN_NEXT, HIGH, HIGH, 0};
Button btnHOME = {BTN_HOME, HIGH, HIGH, 0};

const unsigned long DEBOUNCE_TIME = 45;

void initializeButton(Button &btn) {
  pinMode(btn.pin, INPUT_PULLUP);

  int initialState = digitalRead(btn.pin);

  btn.stableState = initialState;
  btn.lastReading = initialState;
  btn.lastChange = millis();
}

bool buttonPressed(Button &btn) {
  int reading = digitalRead(btn.pin);

  if (reading != btn.lastReading) {
    btn.lastReading = reading;
    btn.lastChange = millis();
  }

  if (millis() - btn.lastChange >= DEBOUNCE_TIME) {
    if (reading != btn.stableState) {
      btn.stableState = reading;

      if (btn.stableState == LOW) {
        return true;
      }
    }
  }

  return false;
}

static const uint8_t DF_RX = 16;
static const uint8_t DF_TX = 17;
static bool goodbyeVoicePlayed = false;
static unsigned long voiceBusyUntil = 0;
static const unsigned long FEEDBACK_AUDIO_MS = 3000;
static const unsigned long NEXT_AUDIO_MS = 2000;
static const unsigned long WELCOME_AUDIO_MS = 3500;
static const unsigned long GOODBYE_AUDIO_MS = 3500;

HardwareSerial dfSerial(2);
DFRobotDFPlayerMini player;
bool dfReady = false;

static void playVoiceTrack(uint8_t trackNumber, unsigned long durationMs) {
  if (!dfReady) {
    return;
  }
  player.playMp3Folder(trackNumber);
  voiceBusyUntil = millis() + durationMs;
}

static bool voicePlaybackInProgress() {
  if (!voiceBusyUntil) {
    return false;
  }
  if (static_cast<int32_t>(millis() - voiceBusyUntil) >= 0) {
    voiceBusyUntil = 0;
    return false;
  }
  return true;
}

static void playGoodbyeVoice() {
  if (!goodbyeVoicePlayed) {
    playVoiceTrack(5, GOODBYE_AUDIO_MS);
    goodbyeVoicePlayed = true;
  }
}

static void initializeDfPlayer() {
  dfSerial.begin(9600, SERIAL_8N1, DF_RX, DF_TX);
  delay(1500);
  dfReady = player.begin(dfSerial);
  if (dfReady) {
    player.volume(25);
    delay(100);
    playVoiceTrack(4, WELCOME_AUDIO_MS);
  }
}

// Décoration : étoiles
void drawStar(int x, int y, uint16_t color) {
  tft.drawLine(x - 7, y, x + 7, y, color);
  tft.drawLine(x, y - 7, x, y + 7, color);
  tft.drawLine(x - 5, y - 5, x + 5, y + 5, color);
  tft.drawLine(x - 5, y + 5, x + 5, y - 5, color);
}

// Écran d'accueil
void drawHomeScreen() {
  tft.fillScreen(CREAM);

  tft.fillCircle(15, 15, 35, ORANGE);
  tft.fillCircle(465, 15, 35, TURQUOISE);

  drawStar(75, 55, CORAL);
  drawStar(405, 65, VIOLET);
  drawStar(55, 235, BLUE);
  drawStar(425, 240, ORANGE);

  tft.setSwapBytes(true);

  int16_t x = (tft.width() - LOGO_WIDTH) / 2;
  int16_t y = 35;

  tft.pushImage(x, y, LOGO_WIDTH, LOGO_HEIGHT, logo);

  tft.pushImage(
    (480 - PROJECT_NAME_WIDTH) / 2,
    180,
    PROJECT_NAME_WIDTH,
    PROJECT_NAME_HEIGHT,
    project_name
  );

#if !DIMA_USE_EMBEDDED_CONTENT
  tft.setTextDatum(MC_DATUM);
  tft.setTextFont(2);
  tft.setTextColor(DARK, CREAM);
  if (DimaUsbReceiver::hasSelectedStudent()) {
    tft.drawString(String("Hello, ") + DimaUsbReceiver::getSelectedStudentName(),
                   240, 208);
  } else {
    tft.drawString("Select a student in the PC app", 240, 208);
  }
#endif

  tft.fillRoundRect(125, 225, 230, 65, 18, TURQUOISE);
  tft.drawRoundRect(125, 225, 230, 65, 18, DARK);

  tft.pushImage(
    (480 - START_BUTTON_WIDTH) / 2,
    230,
    START_BUTTON_WIDTH,
    START_BUTTON_HEIGHT,
    start_button
  );
}

// Dessiner une matière




void drawSubjectCard(
  int x, int y,
  int w, int h,
  uint16_t color,
  const char* label,
  bool selected
) {
  tft.fillRoundRect(x, y, w, h, 15, color);

  if (selected) {
    tft.drawRoundRect(x - 3, y - 3, w + 6, h + 6, 17, DARK);
    tft.drawRoundRect(x - 2, y - 2, w + 4, h + 4, 16, DARK);
  } else {
    tft.drawRoundRect(x, y, w, h, 15, DARK);
  }

  if (label[0] != '\0') {
    tft.setTextFont(1);
    tft.setTextSize(2);
    tft.setTextDatum(MC_DATUM);
    tft.setTextColor(TFT_WHITE, color);

    tft.drawString(label, x + w / 2, y + h / 2);
  }
}


// Menu des matières
void drawSubjectMenu() {
  tft.fillScreen(CREAM);

  // Décoration
  tft.fillCircle(10, 10, 30, ORANGE);
  tft.fillCircle(470, 10, 30, TURQUOISE);

  // Titre
  tft.setTextDatum(MC_DATUM);
  tft.setTextFont(1);
  tft.setTextSize(2);
  tft.setTextColor(DARK, CREAM);
  tft.drawString("Choisir une matiere", 240, 30);

  // Arabe
  drawSubjectCard(
    25, 65, 205, 65,
    TURQUOISE, "", selectedSubject == 0
  );

  tft.setSwapBytes(true);
  tft.pushImage(
    (205 - SUBJECT_ARABIC_WIDTH) / 2 + 25,
    73,
    SUBJECT_ARABIC_WIDTH,
    SUBJECT_ARABIC_HEIGHT,
    subject_arabic
  );

  // Mathématiques
  drawSubjectCard(
    250, 65, 205, 65,
    BLUE, "", selectedSubject == 1
  );

  tft.pushImage(
    (205 - SUBJECT_MATH_WIDTH) / 2 + 250,
    73,
    SUBJECT_MATH_WIDTH,
    SUBJECT_MATH_HEIGHT,
    subject_math
  );

  // Français
  drawSubjectCard(
    25, 155, 205, 60,
    CORAL, "Francais", selectedSubject == 2
  );

  // English
  drawSubjectCard(
    250, 155, 205, 60,
    VIOLET, "English", selectedSubject == 3
  );

  // Sciences
  drawSubjectCard(
    135, 235, 210, 60,
    ORANGE, "Sciences", selectedSubject == 4
  );
}

static const char* selectedSubjectCode() {
  static const char* const subjectCodes[] = {
    "arabic", "mathematics", "french", "english", "science"
  };
  if (selectedSubject < 0 ||
      selectedSubject >= static_cast<int>(sizeof(subjectCodes) / sizeof(subjectCodes[0]))) {
    return nullptr;
  }
  return subjectCodes[selectedSubject];
}

static size_t utf8CharacterSize(const char* text) {
  const uint8_t first = static_cast<uint8_t>(text[0]);
  if (first < 0x80) {
    return 1;
  }
  if ((first & 0xE0) == 0xC0) {
    return 2;
  }
  if ((first & 0xF0) == 0xE0) {
    return 3;
  }
  if ((first & 0xF8) == 0xF0) {
    return 4;
  }
  return 1;
}

static void drawWrappedLine(const char* line, int x, int y, int maxWidth,
                            int lineHeight, int lineIndex, bool centered) {
  if (centered) {
    tft.setTextDatum(MC_DATUM);
    tft.drawString(line, x + maxWidth / 2,
                   y + lineIndex * lineHeight + lineHeight / 2);
  } else {
    tft.setTextDatum(TL_DATUM);
    tft.drawString(line, x, y + lineIndex * lineHeight);
  }
}

static int drawWrappedText(const char* text, int x, int y, int maxWidth,
                           int lineHeight, int maxLines, bool render,
                           bool centered = false) {
  char line[OPTION_BUFFER_SIZE] = {};
  size_t lineLength = 0;
  int lineCount = 0;
  const char* cursor = text;

  while (*cursor && lineCount < maxLines) {
    if (*cursor == '\r') {
      ++cursor;
      continue;
    }
    if (*cursor == '\n') {
      if (lineLength > 0) {
        if (render) {
          drawWrappedLine(line, x, y, maxWidth, lineHeight,
                          lineCount, centered);
        }
        ++lineCount;
        lineLength = 0;
        line[0] = '\0';
      }
      ++cursor;
      continue;
    }

    const size_t characterSize = utf8CharacterSize(cursor);
    if (lineLength + characterSize >= sizeof(line)) {
      if (lineLength == 0) {
        return lineCount;
      }
      if (render) {
        drawWrappedLine(line, x, y, maxWidth, lineHeight,
                        lineCount, centered);
      }
      ++lineCount;
      lineLength = 0;
      line[0] = '\0';
      continue;
    }

    memcpy(line + lineLength, cursor, characterSize);
    lineLength += characterSize;
    line[lineLength] = '\0';
    cursor += characterSize;

    while (lineLength > 0 && tft.textWidth(line) > maxWidth &&
           lineCount < maxLines) {
      size_t splitAt = lineLength;
      for (size_t i = 1; i < lineLength; ++i) {
        if (line[i] == ' ') {
          splitAt = i;
        }
      }

      if (splitAt == lineLength) {
        size_t candidate = 0;
        size_t fittingPrefix = 0;
        while (candidate < lineLength) {
          const size_t nextSize = utf8CharacterSize(line + candidate);
          candidate += nextSize;
          const char saved = line[candidate];
          line[candidate] = '\0';
          const int width = tft.textWidth(line);
          line[candidate] = saved;
          if (width > maxWidth) {
            if (fittingPrefix == 0) {
              fittingPrefix = candidate;
            }
            break;
          }
          fittingPrefix = candidate;
        }
        splitAt = fittingPrefix;
      }
      if (splitAt == 0) {
        splitAt = utf8CharacterSize(line);
      }

      const char saved = line[splitAt];
      line[splitAt] = '\0';
      if (render) {
        drawWrappedLine(line, x, y, maxWidth, lineHeight,
                        lineCount, centered);
      }
      line[splitAt] = saved;
      ++lineCount;

      size_t remainderStart = splitAt;
      if (saved == ' ') {
        ++remainderStart;
        while (remainderStart < lineLength && line[remainderStart] == ' ') {
          ++remainderStart;
        }
      }
      lineLength -= remainderStart;
      memmove(line, line + remainderStart, lineLength);
      line[lineLength] = '\0';
    }
  }

  if (lineLength > 0 && lineCount < maxLines) {
    if (render) {
      drawWrappedLine(line, x, y, maxWidth, lineHeight,
                      lineCount, centered);
    }
    ++lineCount;
  }
  if (render) {
    tft.setTextDatum(TL_DATUM);
  }
  return lineCount;
}

#if !DIMA_USE_EMBEDDED_CONTENT
struct ExerciseSearch {
  const char* subject;
  size_t targetIndex;
  size_t matchingExercisesSeen;
  bool found;
  bool copyFailed;
};
#endif

static bool copyTextBuffer(char* destination, size_t capacity,
                           const char* source) {
  if (!destination || !source || capacity == 0) {
    return false;
  }
  const size_t length = strlen(source);
  if (length >= capacity) {
    return false;
  }
  memcpy(destination, source, length + 1);
  return true;
}

#if !DIMA_USE_EMBEDDED_CONTENT
static uint16_t blend565(uint16_t foreground, uint16_t background,
                         uint8_t alpha) {
  const uint16_t red = static_cast<uint16_t>(
    ((((foreground >> 11) & 0x1F) * alpha) +
     (((background >> 11) & 0x1F) * (15 - alpha)) + 7) / 15);
  const uint16_t green = static_cast<uint16_t>(
    ((((foreground >> 5) & 0x3F) * alpha) +
     (((background >> 5) & 0x3F) * (15 - alpha)) + 7) / 15);
  const uint16_t blue = static_cast<uint16_t>(
    (((foreground & 0x1F) * alpha) +
     ((background & 0x1F) * (15 - alpha)) + 7) / 15);
  return static_cast<uint16_t>((red << 11) | (green << 5) | blue);
}

static bool drawArabicBitmap(const char* relativePath, uint32_t offset,
                             int x, int y,
                             int maxWidth, int maxHeight,
                             uint16_t foreground, uint16_t background) {
  if (!relativePath ||
      !DimaUsbReceiver::isSafePackagePath(relativePath) ||
      strncmp(relativePath, "content/text/", 13) != 0) {
    return false;
  }

  DimaUsbReceiver::ActivePackageInfo activePackage;
  if (DimaUsbReceiver::getActivePackageInfo(activePackage) !=
      DimaUsbReceiver::ActivePackageStatus::Ready) {
    return false;
  }

  fs::File bitmap = LittleFS.open(
    activePackage.directory + "/" + relativePath, FILE_READ);
  if (!bitmap || bitmap.isDirectory()) {
    bitmap.close();
    return false;
  }
  if (offset > bitmap.size() ||
      bitmap.size() - offset < 8 ||
      !bitmap.seek(offset)) {
    bitmap.close();
    return false;
  }
  uint8_t header[8] = {};
  if (bitmap.read(header, sizeof(header)) != sizeof(header) ||
      memcmp(header, "DAR1", 4) != 0) {
    bitmap.close();
    return false;
  }

  const uint16_t width = static_cast<uint16_t>(header[4] | (header[5] << 8));
  const uint16_t height = static_cast<uint16_t>(header[6] | (header[7] << 8));
  const size_t rowBytes = (width + 1U) / 2U;
  const size_t expectedSize = sizeof(header) + rowBytes * height;
  if (width == 0 || height == 0 || width > SCREEN_W || height > SCREEN_H ||
      width > maxWidth || height > maxHeight || x < 0 || y < 0 ||
      x + width > SCREEN_W || y + height > SCREEN_H ||
      expectedSize > bitmap.size() - offset) {
    bitmap.close();
    return false;
  }

  uint8_t packedRow[(SCREEN_W + 1) / 2] = {};
  uint16_t colorRow[SCREEN_W] = {};
  for (uint16_t row = 0; row < height; ++row) {
    if (bitmap.read(packedRow, rowBytes) != rowBytes) {
      bitmap.close();
      return false;
    }
    for (uint16_t column = 0; column < width; ++column) {
      const uint8_t packed = packedRow[column / 2];
      const uint8_t alpha = column % 2 == 0 ? packed >> 4 : packed & 0x0F;
      colorRow[column] = blend565(foreground, background, alpha);
    }
    tft.pushRect(x, y + row, width, 1, colorRow);
  }
  bitmap.close();
  return true;
}
#endif

#if !DIMA_USE_EMBEDDED_CONTENT
static bool captureExercise(const DimaActivePackageReader::ExerciseView& exercise,
                            void* context) {
  ExerciseSearch& search = *static_cast<ExerciseSearch*>(context);
  if (!exercise.module || strcmp(exercise.module->subject, search.subject) != 0) {
    return false;
  }
  if (search.matchingExercisesSeen++ != search.targetIndex) {
    return false;
  }

  bool copied = copyTextBuffer(currentModuleTitle, sizeof(currentModuleTitle),
                              exercise.module->title) &&
                copyTextBuffer(currentQuestion, sizeof(currentQuestion),
                              exercise.question) &&
                copyTextBuffer(currentExerciseId, sizeof(currentExerciseId),
                               exercise.exerciseId) &&
                copyTextBuffer(currentModuleId, sizeof(currentModuleId),
                               exercise.module->moduleId);
  memset(currentArabicTitleBitmap, 0, sizeof(currentArabicTitleBitmap));
  memset(currentArabicQuestionBitmap, 0, sizeof(currentArabicQuestionBitmap));
  memset(currentArabicOptionBitmaps, 0, sizeof(currentArabicOptionBitmaps));
  currentArabicTitleBitmapOffset = 0;
  currentArabicQuestionBitmapOffset = 0;
  memset(currentArabicOptionBitmapOffsets, 0,
         sizeof(currentArabicOptionBitmapOffsets));
  if (exercise.moduleTitleBitmap && exercise.moduleTitleBitmap[0]) {
    copied = copied &&
      copyTextBuffer(currentArabicTitleBitmap,
                     sizeof(currentArabicTitleBitmap),
                     exercise.moduleTitleBitmap);
    currentArabicTitleBitmapOffset = exercise.moduleTitleBitmapOffset;
  }
  if (exercise.questionBitmap && exercise.questionBitmap[0]) {
    copied = copied &&
      copyTextBuffer(currentArabicQuestionBitmap,
                     sizeof(currentArabicQuestionBitmap),
                     exercise.questionBitmap);
    currentArabicQuestionBitmapOffset = exercise.questionBitmapOffset;
  }
  currentOptionCount = static_cast<uint8_t>(exercise.options.size());
  memset(currentOptions, 0, sizeof(currentOptions));
  for (size_t i = 0; copied && i < currentOptionCount; ++i) {
    const char* optionText =
      exercise.options[i]["text"].as<const char*>();
    copied = copyTextBuffer(currentOptions[i], sizeof(currentOptions[i]),
                            optionText);
    if (copied && exercise.optionBitmaps.size() == currentOptionCount) {
      JsonObjectConst bitmapRef =
        exercise.optionBitmaps[i].as<JsonObjectConst>();
      const char* bitmap = bitmapRef["file"].as<const char*>();
      copied = copyTextBuffer(currentArabicOptionBitmaps[i],
                              sizeof(currentArabicOptionBitmaps[i]), bitmap);
      currentArabicOptionBitmapOffsets[i] =
        bitmapRef["offset"].as<uint32_t>();
    }
  }

  if (copied) {
    currentCorrectAnswer = exercise.correctAnswer;
    currentMaxPoints = exercise.points;
    selectedOption = 0;
    answerSubmitted = false;
    answerWasCorrect = false;
    currentResultSaved = false;
    exerciseSequenceEnded = false;
  }
  search.found = true;
  search.copyFailed = !copied;
  return true;
}

static bool loadExercise(size_t exerciseIndex) {
  const char* subject = selectedSubjectCode();
  if (!subject) {
    return false;
  }

  ExerciseSearch search = {subject, exerciseIndex, 0, false, false};
  DimaActivePackageReader::readActivePackage(
    activePackageReadReport, captureExercise, &search);
  return search.found && !search.copyFailed;
}
#else
static bool loadExercise(size_t exerciseIndex) {
  const char* subject = selectedSubjectCode();
  if (!subject) {
    return false;
  }

  size_t matchingExercisesSeen = 0;
  subjectHasExercises = false;
  for (size_t i = 0; i < DimaEmbeddedContent::EXERCISE_COUNT; ++i) {
    const DimaEmbeddedContent::Exercise& exercise =
      DimaEmbeddedContent::EXERCISES[i];
    if (!exercise.subject || strcmp(exercise.subject, subject) != 0) {
      continue;
    }
    subjectHasExercises = true;
    if (matchingExercisesSeen++ != exerciseIndex) {
      continue;
    }
    if (!exercise.module_title || !exercise.question || !exercise.type ||
        strcmp(exercise.type, "mcq_single") != 0 ||
        exercise.option_count < 2 || exercise.option_count > 4 ||
        exercise.correct_answer < 0 ||
        exercise.correct_answer >= exercise.option_count) {
      return false;
    }

    bool copied = copyTextBuffer(currentModuleTitle, sizeof(currentModuleTitle),
                                 exercise.module_title) &&
                  copyTextBuffer(currentQuestion, sizeof(currentQuestion),
                                 exercise.question) &&
                  copyTextBuffer(currentExerciseId, sizeof(currentExerciseId),
                                 exercise.exercise_id) &&
                  copyTextBuffer(currentModuleId, sizeof(currentModuleId),
                                 exercise.module_id);
    currentOptionCount = exercise.option_count;
    memset(currentOptions, 0, sizeof(currentOptions));
    memset(currentArabicTitleBitmap, 0, sizeof(currentArabicTitleBitmap));
    memset(currentArabicQuestionBitmap, 0, sizeof(currentArabicQuestionBitmap));
    memset(currentArabicOptionBitmaps, 0, sizeof(currentArabicOptionBitmaps));
    currentArabicTitleBitmapOffset = 0;
    currentArabicQuestionBitmapOffset = 0;
    memset(currentArabicOptionBitmapOffsets, 0,
           sizeof(currentArabicOptionBitmapOffsets));
    for (size_t option = 0; copied && option < currentOptionCount; ++option) {
      copied = copyTextBuffer(currentOptions[option], sizeof(currentOptions[option]),
                              exercise.options[option]);
    }
    if (!copied) {
      return false;
    }

    currentCorrectAnswer = exercise.correct_answer;
    currentMaxPoints = 1;
    selectedOption = 0;
    answerSubmitted = false;
    answerWasCorrect = false;
    currentResultSaved = false;
    exerciseSequenceEnded = false;
    return true;
  }
  return false;
}
#endif

static void drawOptionCards(int optionsY) {
  const int cardHeight = 62;
  const int cardWidth = 215;
  const int cardGapX = 10;
  const uint16_t optionColors[] = {
    tft.color565(190, 231, 220),
    tft.color565(194, 214, 250),
    tft.color565(255, 211, 205),
    tft.color565(224, 211, 247)
  };
  const uint16_t selectedColor = tft.color565(255, 235, 155);

  for (uint8_t i = 0; i < currentOptionCount; ++i) {
    const int x = 20 + (i % 2) * (cardWidth + cardGapX);
    const int y = optionsY + (i / 2) * (cardHeight + 8);
    const bool selected = i == selectedOption;
    const uint16_t cardColor = selected ? selectedColor : optionColors[i];
    tft.fillRoundRect(x - 4, y - 4, cardWidth + 8, cardHeight + 8, 13, CREAM);
    tft.fillRoundRect(x, y, cardWidth, cardHeight, 9, cardColor);
#if !DIMA_USE_EMBEDDED_CONTENT
    const bool hasArabicOptionBitmap =
      currentArabicOptionBitmaps[i][0] != '\0';
    if (hasArabicOptionBitmap) {
      if (!drawArabicBitmap(currentArabicOptionBitmaps[i],
                            currentArabicOptionBitmapOffsets[i], x + 8, y + 4,
                            cardWidth - 16, cardHeight - 8,
                            DARK, cardColor)) {
        tft.setTextColor(DARK, cardColor);
        tft.setTextFont(2);
        tft.setTextDatum(MC_DATUM);
        tft.drawString("Text unavailable", x + cardWidth / 2,
                       y + cardHeight / 2);
        tft.setTextDatum(TL_DATUM);
      }
    } else
#endif
    {
      tft.setTextColor(DARK, cardColor);
      tft.setTextSize(1);
      int optionFont = 4;
      int optionLineHeight = 28;
      tft.setTextFont(optionFont);
      int optionLines = drawWrappedText(
        currentOptions[i], x + 8, y, cardWidth - 16,
        optionLineHeight, 3, false);
      if (optionLines > 2) {
        optionFont = 2;
        optionLineHeight = 18;
        tft.setTextFont(optionFont);
        optionLines = drawWrappedText(
          currentOptions[i], x + 8, y, cardWidth - 16,
          optionLineHeight, 4, false);
      }
      if (optionLines > 3) {
        optionFont = 1;
        optionLineHeight = 12;
        tft.setTextFont(optionFont);
        optionLines = drawWrappedText(
          currentOptions[i], x + 8, y, cardWidth - 16,
          optionLineHeight, 4, false);
      }
      const int optionTextY =
        y + (cardHeight - optionLines * optionLineHeight) / 2;
      tft.setTextFont(optionFont);
      drawWrappedText(currentOptions[i], x + 8, optionTextY,
                      cardWidth - 16, optionLineHeight, optionLines, true, true);
    }

    tft.drawRoundRect(x, y, cardWidth, cardHeight, 9, DARK);
    if (selected) {
      tft.drawRoundRect(x - 4, y - 4, cardWidth + 8, cardHeight + 8, 13, DARK);
      tft.drawRoundRect(x - 2, y - 2, cardWidth + 4, cardHeight + 4, 11,
                        TFT_WHITE);
    }
  }
}

static void drawExerciseScreen() {
  tft.fillScreen(CREAM);
  tft.fillCircle(10, 10, 30, ORANGE);
  tft.fillCircle(470, 10, 30, TURQUOISE);
  tft.setTextDatum(TL_DATUM);
  tft.setTextFont(2);
  tft.setTextSize(1);
  tft.setTextColor(DARK, CREAM);

  if (exerciseSequenceEnded) {
    tft.setTextDatum(MC_DATUM);
    tft.setTextFont(4);
#if DIMA_USE_EMBEDDED_CONTENT
    const char* message =
      DimaEmbeddedContent::EXERCISE_COUNT == 0
        ? "Aucun exercice selectionne"
        : (subjectHasExercises ? "No more exercises"
                               : "Aucun exercice pour cette matiere");
#else
    const char* message = activePackageReadReport.errorCount == 0
      ? "No more exercises"
      : "Unable to load exercise";
#endif
    tft.drawString(message, 240, 130);
    tft.setTextFont(2);
#if !DIMA_USE_EMBEDDED_CONTENT
    if (activePackageReadReport.errorCount > 0 &&
        activePackageReadReport.firstErrorMessage) {
      tft.drawString(activePackageReadReport.firstErrorMessage, 240, 190);
    }
#endif
    tft.drawString("Press OK for subjects", 240, 270);
    return;
  }

  const int titleLineHeight = 20;
  int titleLines = 0;
#if !DIMA_USE_EMBEDDED_CONTENT
  const bool hasArabicTitleBitmap = currentArabicTitleBitmap[0] != '\0';
  if (hasArabicTitleBitmap) {
    if (!drawArabicBitmap(currentArabicTitleBitmap,
                          currentArabicTitleBitmapOffset, 20, 10, 440, 40,
                          DARK, CREAM)) {
      tft.setTextColor(CORAL, CREAM);
      tft.drawString("Arabic title image missing", 20, 10);
    }
    titleLines = 2;
  } else
#endif
  {
    titleLines = drawWrappedText(
      currentModuleTitle, 20, 10, 440, titleLineHeight, 2, false);
    drawWrappedText(currentModuleTitle, 20, 10, 440,
                    titleLineHeight, titleLines, true);
  }

  const int questionY = 10 + titleLines * titleLineHeight + 6;
  const int cardHeight = 62;
  const int cardGapY = 8;
  const int maxOptionsY =
    SCREEN_H - 2 * (cardHeight + cardGapY) - 44;
  const int maxQuestionHeight = maxOptionsY - questionY - 8;
  int questionHeight = 0;
#if !DIMA_USE_EMBEDDED_CONTENT
  const bool hasArabicQuestionBitmap = currentArabicQuestionBitmap[0] != '\0';
  if (hasArabicQuestionBitmap) {
    questionHeight = 72;
    if (!drawArabicBitmap(currentArabicQuestionBitmap,
                          currentArabicQuestionBitmapOffset, 20, questionY, 440,
                          questionHeight, DARK, CREAM)) {
      tft.setTextColor(CORAL, CREAM);
      tft.drawString("Arabic question image missing", 20, questionY);
    }
  } else
#endif
  {
    int questionLineHeight = 30;
    int questionFont = 4;
    tft.setTextFont(questionFont);
    tft.setTextSize(1);
    int questionLines =
      drawWrappedText(currentQuestion, 20, questionY, 440, questionLineHeight, 20, false);

    if (questionLines * questionLineHeight > maxQuestionHeight) {
      questionFont = 2;
      questionLineHeight = 18;
      tft.setTextFont(questionFont);
      questionLines =
        drawWrappedText(currentQuestion, 20, questionY, 440, questionLineHeight, 20, false);
    }

    if (questionLines * questionLineHeight > maxQuestionHeight) {
      questionFont = 1;
      questionLineHeight = 12;
      tft.setTextFont(questionFont);
      const int maxQuestionLines = maxQuestionHeight / questionLineHeight;
      questionLines = drawWrappedText(
        currentQuestion, 20, questionY, 440, questionLineHeight,
        maxQuestionLines, false);
    }

    tft.setTextFont(questionFont);
    drawWrappedText(currentQuestion, 20, questionY, 440,
                    questionLineHeight, questionLines, true);
    questionHeight = questionLines * questionLineHeight;
  }

  const int optionsY = questionY + questionHeight + 8;
  currentOptionsY = optionsY;
  drawOptionCards(optionsY);

  const int optionRows = (currentOptionCount + 1) / 2;
  const int footerY = optionsY + optionRows * (cardHeight + cardGapY) + 2;
  if (answerSubmitted) {
    tft.setTextFont(2);
    tft.setTextColor(currentResultSaved
                       ? (answerWasCorrect ? TURQUOISE : CORAL)
                       : CORAL,
                     CREAM);
    tft.drawString(
      currentResultSaved ? (answerWasCorrect ? "Correct!" : "Try again")
                         : "Result not saved - press NEXT to retry",
      20, footerY);
  }
  tft.setTextFont(2);
  tft.setTextColor(DARK, CREAM);
  tft.drawString(
    answerSubmitted
      ? (currentResultSaved ? "NEXT: next question  |  HOME: home"
                            : "NEXT: retry save  |  HOME: home")
      : "NEXT: choose  |  OK: answer  |  HOME: home",
    20, 302);
}

static void startSelectedSubjectExercises() {
  goodbyeVoicePlayed = false;
  currentExerciseIndex = 0;
  exerciseSequenceEnded = false;
  if (loadExercise(currentExerciseIndex)) {
    currentScreen = EXERCISE_SCREEN;
    drawExerciseScreen();
  } else {
    exerciseSequenceEnded = true;
    currentScreen = EXERCISE_SCREEN;
    drawExerciseScreen();
  }
  playVoiceTrack(4, WELCOME_AUDIO_MS);
}

// Écran temporaire après confirmation
void drawSubjectScreen() {
  tft.fillScreen(CREAM);

  tft.setTextDatum(MC_DATUM);
  tft.setTextFont(4);
  tft.setTextColor(DARK, CREAM);

  if (selectedSubject == 0) {
    tft.drawString("العربية", 240, 130);
  }
  else if (selectedSubject == 1) {
    tft.drawString("Math", 240, 130);
  }
  else {
    tft.drawString(subjectNames[selectedSubject], 240, 130);
  }

  tft.setTextFont(2);
  tft.drawString("Press HOME to return", 240, 270);
}

// Gestion de la navigation
void handleButtons() {
  if (voicePlaybackInProgress()) {
    return;
  }

  // HOME : retour à l'accueil depuis n'importe quel écran
  if (buttonPressed(btnHOME)) {
    const bool shouldPlayGoodbye = currentScreen != HOME_SCREEN;
    currentScreen = HOME_SCREEN;
    drawHomeScreen();
    if (shouldPlayGoodbye) {
      playGoodbyeVoice();
    }
    return;
  }

  if (currentScreen == EXERCISE_SCREEN) {
    if (exerciseSequenceEnded) {
      if (buttonPressed(btnOK)) {
        currentScreen = SUBJECT_MENU;
        drawSubjectMenu();
      }
      return;
    }

    if (buttonPressed(btnNEXT)) {
      if (answerSubmitted) {
#if !DIMA_USE_EMBEDDED_CONTENT
        if (!currentResultSaved) {
          currentResultSaved = DimaUsbReceiver::appendExerciseResult(
            currentExerciseId, currentModuleId, selectedOption,
            currentCorrectAnswer, currentMaxPoints);
          if (!currentResultSaved) {
            drawExerciseScreen();
            return;
          }
        }
#endif
        const size_t nextExerciseIndex = currentExerciseIndex + 1;
        if (loadExercise(nextExerciseIndex)) {
          currentExerciseIndex = nextExerciseIndex;
          playVoiceTrack(3, NEXT_AUDIO_MS);
        } else {
          exerciseSequenceEnded = true;
        }
        drawExerciseScreen();
        if (exerciseSequenceEnded) {
          playGoodbyeVoice();
        }
        return;
      }
      if (currentOptionCount > 0) {
        selectedOption =
          static_cast<uint8_t>((selectedOption + 1) % currentOptionCount);
        drawOptionCards(currentOptionsY);
      }
    }

    if (!answerSubmitted && buttonPressed(btnOK)) {
      answerWasCorrect =
        currentCorrectAnswer >= 0 &&
        selectedOption == static_cast<uint8_t>(currentCorrectAnswer);
      answerSubmitted = true;
#if !DIMA_USE_EMBEDDED_CONTENT
      currentResultSaved = DimaUsbReceiver::appendExerciseResult(
        currentExerciseId, currentModuleId, selectedOption,
        currentCorrectAnswer, currentMaxPoints);
#else
      currentResultSaved = true;
#endif
      drawExerciseScreen();
      playVoiceTrack(answerWasCorrect ? 1 : 2, FEEDBACK_AUDIO_MS);
    }
    return;
  }

  // NEXT : changer la matière sélectionnée
  if (currentScreen == SUBJECT_MENU) {

    if (buttonPressed(btnNEXT)) {
      selectedSubject = (selectedSubject + 1) % 5;

      drawSubjectMenu();
    }

    // OK : confirmer la matière
    if (buttonPressed(btnOK)) {
      startSelectedSubjectExercises();
    }
  }

  // Depuis l'accueil, OK ouvre le menu
  else if (currentScreen == HOME_SCREEN) {

    if (buttonPressed(btnOK)) {
#if !DIMA_USE_EMBEDDED_CONTENT
      if (!DimaUsbReceiver::hasSelectedStudent()) {
        drawHomeScreen();
        return;
      }
#endif
      currentScreen = SUBJECT_MENU;
      selectedSubject = 0;

      drawSubjectMenu();
    }
  }

  // Depuis l'écran matière, OK retourne au menu
  else if (currentScreen == SUBJECT_SCREEN) {

    if (buttonPressed(btnOK)) {
      currentScreen = SUBJECT_MENU;
      drawSubjectMenu();
    }
  }
}



void setup() {
#if !DIMA_USE_EMBEDDED_CONTENT
  Serial.begin(115200);
  DimaUsbReceiver::begin();
  DimaActivePackageReader::readActivePackage(activePackageReadReport);
#endif

  // Initialisation des boutons
  initializeButton(btnOK);
  initializeButton(btnNEXT);
  initializeButton(btnHOME);

  // Initialisation écran
  tft.init();
  tft.setRotation(1);

  // Palette
  ORANGE    = tft.color565(255, 184, 77);
  TURQUOISE = tft.color565(84, 199, 181);
  BLUE      = tft.color565(108, 143, 232);
  CORAL     = tft.color565(244, 127, 131);
  VIOLET    = tft.color565(168, 139, 232);
  CREAM     = tft.color565(255, 244, 218);
  WHITE     = TFT_WHITE;
  DARK      = tft.color565(32, 54, 83);

  tft.setSwapBytes(true);

  // Toujours démarrer sur l'accueil
  currentScreen = HOME_SCREEN;
  drawHomeScreen();
  initializeDfPlayer();
}

void loop() {
#if !DIMA_USE_EMBEDDED_CONTENT
  DimaUsbReceiver::poll();
#endif
  handleButtons();
}
