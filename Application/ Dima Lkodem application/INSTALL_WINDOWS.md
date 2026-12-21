# Dima Lkodem - Installation Windows

## 1. Prérequis

- Windows 10 ou 11
- Python 3.11 installé sur le système
- Accès au dossier du projet

## 2. Dépendances nécessaires

Les dépendances suivantes sont installées automatiquement par le script de build :

- PySide6
- jsonschema
- pyserial
- pytest
- pillow
- pyinstaller

Le script de build créé un environnement virtuel local et installe les paquets dans ce virtualenv.

## 3. Fichier exécutable produit

Le binaire Windows généré est ici :

- DimaLkodem/dist/DimaLkodem/DimaLkodem.exe

## 4. Lancer l’application

1. Ouvrir le dossier DimaLkodem/dist/DimaLkodem
2. Double-cliquer sur DimaLkodem.exe
3. Si Windows affiche une alerte de sécurité, cliquer sur Plus d’informations puis Exécuter quand même

## 5. Rebuild si nécessaire

Depuis le dossier du projet, ouvrir une console PowerShell puis lancer :

- ./DimaLkodem/build_exe.bat

Le script exécute :

- création du virtualenv
- installation des dépendances
- lancement des tests
- génération du .exe

## 6. Résolution de problèmes

### Le .exe ne démarre pas
- vérifier que les fichiers du dossier dist sont complets
- vérifier que le dossier partagé de données est présent
- relancer le build depuis la racine du projet

### Une dépendance manque
- ouvrir une console PowerShell au niveau du projet
- lancer :
  - python -m pip install -r DimaLkodem/requirements-dev.txt

## 7. Remarque importante

Cette version est une application de bureau Windows. La partie hardware ESP32 est encore une étape suivante et n’est pas validée sur le matériel réel par cette build.
