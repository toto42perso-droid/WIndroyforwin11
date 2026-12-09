# Android portable pour Windows 11 — prototype

Ce dépôt contient un **prototype de lanceur et de panneau de contrôle**, pas Windroy : les recherches n'ont pas permis de trouver son code source officiel ([winstall](https://winstall.app/apps/andem81.Windroy), [TechSpot](https://www.techspot.com/downloads/6124-windroy.html)). Le moteur envisagé est l'Android Emulator de Google, pas un port natif comme Windroy. Il exécute un système Android invité en **émulation logicielle**, sans exiger Hyper-V ni un autre hyperviseur. Il reste une machine virtuelle émulée en logiciel. Google précise que ce mode est **non pris en charge et très lent** ([documentation](https://developer.android.com/studio/run/emulator-commandline.html)). Il peut ne pas fonctionner suivant les versions du moteur et de l'image ; les jeux et les applications ARM peuvent ne pas fonctionner ou être inutilisables.

**Ce n'est pas encore un produit prêt à l'emploi :** le SDK, l'image Android, Java et Python ne sont pas fournis ; aucun Android n'a été démarré ou testé sous Windows ici. Le lanceur et son panneau sont du code source ; le SDK de Google contient ses propres composants et licences et n'est pas présenté comme entièrement open source. Il faut accepter ses licences et vérifier les droits de redistribution avant de créer une archive distribuable. Aucune modification de la sécurité Windows, aucun pilote et aucune élévation ne sont demandés par le lanceur.

## Fonctionnalités du prototype

- Lance un AVD sur le port fixe 5554 avec `-accel off` et `ANDROID_I_WANT_MY_TCG=yes` ; un cœur CPU, rendu graphique logiciel par défaut, pas de snapshot. Un choix expérimental permet d’utiliser la carte graphique du PC sans activer d’hyperviseur.
- Panneau dans une fenêtre séparée : touches Android, installation d'APK, position GPS, valeurs simulées de quatre capteurs. Le menu s'ouvre au lancement du prototype et se ferme quand le processus Android se termine ; fermer le menu termine l'émulateur. Il ne s'ouvre pas automatiquement si l'émulateur est lancé autrement.
- Les commandes ADB ciblent uniquement `emulator-5554`. Le port doit être libre. Les commandes échouent tant qu'Android/ADB n'est pas prêt ou si l'image ne prend pas en charge la fonction ; consulter le message affiché. Les capteurs sont des valeurs simulées, pas la lecture des capteurs physiques du PC. Le bouton Arrêter termine le processus : des données non enregistrées peuvent être perdues.

## Préparation automatique sans administrateur (Windows 11 x64)

1. Placez le projet dans un dossier inscriptible **au chemin court**, par exemple `C:\Users\votre-nom\AP` : les outils Android contiennent des chemins très longs et peuvent dépasser la limite de Windows. Vérifiez que plusieurs Go sont disponibles. Une connexion Internet est nécessaire.
2. Double-cliquez sur `Preparer.bat`. Le script demande votre accord pour les conditions des outils Google, télécharge et vérifie les archives Python, JDK et outils SDK, puis vous laisse lire et accepter chaque licence SDK. Répondez `no` si l'outil demande un profil matériel personnalisé. Il installe Android 10 (API 29), crée l'AVD `PortableAndroid` et n'installe aucun pilote d'hyperviseur.
3. Lancez `Lancer.bat` puis cliquez sur **Démarrer**. Le premier démarrage peut être extrêmement long. Les ports 5554 et 5555 doivent être libres. La fenêtre de l'émulateur affiche ses propres erreurs de démarrage.

Les outils sont téléchargés auprès de Google et GitHub dans le dossier du projet : Python (python-build-standalone), JDK Temurin, SDK Android, outils de compilation et image Google APIs x86_64. Ils ont leurs propres licences et ne sont pas tous open source ; leur utilisation et redistribution restent soumises à leurs conditions. Le script utilise des versions fixes pour les archives initiales, mais `sdkmanager` choisit les versions disponibles des autres paquets. L'image Google APIs n'assure pas la présence du Play Store. Les données et téléchargements locaux sont exclus de Git. Vous pouvez relancer la préparation après un échec ; les dossiers incomplets peuvent devoir être renommés manuellement, sans supprimer l'AVD.

**Limites :** le script et les archives Windows n'ont pas été testés dans cet environnement Linux. Le fonctionnement sous Windows, le mode logiciel et l'absence de demande d'élévation par les composants tiers ne sont pas garantis. Aucun outil n'est installé automatiquement sur votre PC depuis cette session. Après déplacement du projet, les fichiers de configuration de l'AVD peuvent conserver des chemins absolus : la portabilité après déplacement n'est pas encore garantie. Sauvegardez `.android/` avant toute recréation de l'AVD. Ne désactivez pas les protections Windows pour contourner ces difficultés.

## Autre moteur : essai QEMU en mode live (expérimental)

Cette piste utilise QEMU indépendant plutôt que le moteur de Google. **Elle ne remplace pas encore le produit : installation et démarrage Android non vérifiés, pas de réseau, pas de menu capteurs ni d'installation d'APK automatisée.** La commande utilise explicitement `accel=tcg` (CPU entièrement logiciel), sans Hyper-V. Le mode live ne connecte pas de disque ; les modes installation et disque connectent uniquement un fichier `donnees-qemu/android.qcow2` dans le projet, jamais de disque physique. L'ISO est attachée en lecture seule. L'ISO n'est pas fournie, et QEMU non plus. Des composants tiers peuvent créer des traces système malgré la redirection des fichiers temporaires dans le dossier.

1. Enregistrez votre travail et fermez les autres émulateurs. Python local doit déjà être présent grâce à `Preparer.bat`.
2. Téléchargez une archive Windows x64 du projet tiers [QEMU portable 11.1.3](https://github.com/jzombie/lab-qemu-portable/releases/tag/qemu-v11.1.3) : `qemu-portable-win-x64-UCRT64-11.1.3.zip`. Ce binaire n'est pas fourni ou validé par ce projet. Vérifiez son SHA-256 `6e7f5b637a226ecc8dc41489acf73d84f7129b53bc1728be1b362ce1f6cd880f` et ses licences avant utilisation. Décompressez **tout** son contenu dans `qemu/` afin d'avoir `qemu/qemu-system-x86_64.exe` et `qemu/share/bios-256k.bin` ; gardez ses DLL et firmwares avec lui.
3. Procurez-vous une image Android x86 pour PC au format ISO depuis une source fiable, vérifiez son intégrité et placez-la dans `images/`. Par exemple, une [image Bliss OS 12.12 Android 10 du projet blissos-dev](https://sourceforge.net/projects/blissos-dev/files/Android-Generic/PC/bliss/Bliss-OS_v12.12-android_x86_64-202009180933_k-kernel-5.8-si-next-rmi_m-q_dgc-q-x86-generic_gms_cros-wv.iso/download) est historique et expérimentale (SHA-256 indiqué par la page : `9e8df7327b8e2cd65949012cde0a234b46575f5356c317d94c0ec2736e8205c0`). Ni cette image ni sa compatibilité QEMU/TCG n'ont été testées ici. Ne suivez pas ses instructions d'installation sur disque ou de modification du BIOS : il s'agit uniquement d'un test dans QEMU.
4. Lancez `Test-QEMU.bat` et sélectionnez l'exécutable QEMU et l'ISO **dans le dossier du projet**. Cliquez sur **Créer le disque virtuel** : un fichier extensible de capacité maximale 16 Go est créé dans `donnees-qemu/`. Prévoyez suffisamment de place ; le fichier grossira avec l'installation. Un disque existant n'est jamais écrasé automatiquement.
5. Sélectionnez **Installation depuis l’ISO**, puis démarrez QEMU. Dans le menu de l'ISO à l'intérieur de QEMU, choisissez l'installation et suivez les instructions ; **seul le disque virtuel de 16 Go doit être visible comme destination**. Si ce n'est pas le cas, arrêtez sans formater. Le formatage et l'installation effaceront tout ce qui se trouve dans ce disque virtuel. Ne lancez jamais l'installateur sur Windows lui-même, une clé USB ou un disque physique. L'installateur peut demander la création d'une partition et un chargeur de démarrage ; sa compatibilité et les étapes exactes ne sont pas vérifiées.
6. Après l'installation, fermez QEMU, relancez `Test-QEMU.bat` et choisissez **Démarrer le disque virtuel installé**. Aucun ISO n'est attaché dans ce mode et aucun fichier ISO n'est requis : le champ Image Android peut rester vide. Les données, si l'installation réussit, restent dans `donnees-qemu/android.qcow2`. Sauvegardez ce fichier avant tout nouvel essai d'installation. Le journal est `.runtime/qemu-test.log` ; il peut contenir des chemins personnels.

Les boutons **Arrêter QEMU**, **Ouvrir le journal QEMU** et **Ouvrir le dossier des données** restent disponibles pendant un essai. Un code 0 à la fermeture signifie seulement que QEMU s'est arrêté normalement : un invité qui redémarre ou s'arrête produit aussi ce code. Quand l'option série est cochée, le panneau indique si le journal est vide, car Android n'écrit pas forcément sur ce port.

Avant le démarrage, le lanceur compare la mémoire demandée avec la mémoire physique actuellement disponible (réserve de 512 Mio) et demande confirmation si elle risque de manquer. Ce contrôle n'utilise aucune élévation et n'est qu'une estimation.

Les sélecteurs de mémoire et de cœurs permettent des essais TCG (par défaut 2048 Mio et 2 cœurs). Sur un PC à court de RAM, essayer 1536 Mio et 1 cœur peut réduire la pression mémoire, mais peut aussi être plus lent ou insuffisant pour Android. Aucun gain ni démarrage ne sont garantis.

La case **Enregistrer la sortie série pour diagnostic** enregistre la sortie série invitée dans `.runtime/qemu-serial.log` (écrasé au prochain essai avec cette option). Selon l’ISO, le fichier peut rester vide si Android ne journalise pas sur le port série ; il peut contenir des informations personnelles. Le logiciel ne peut pas corriger ce comportement de l’invité.

La case **Autoriser le redémarrage automatique (test)** retire `-no-reboot` : un redémarrage invité peut relancer l’ISO et boucler ; un arrêt peut toujours fermer QEMU. Elle est décochée par défaut.

Le mode **Live** reste disponible et ne connecte pas de disque, mais l'ISO Android 10 conseillée a échoué dans ce mode avec GearLock. Le disque virtuel est une tentative, pas une garantie de correction. Pour retirer le projet, fermez QEMU puis supprimez son dossier ; Windows et les outils tiers peuvent conserver des journaux externes que ce projet ne maîtrise pas.

Pour calculer une empreinte sous Windows, dans PowerShell : `Get-FileHash -Algorithm SHA256 -LiteralPath "chemin-vers-le-fichier"`. Le mode TCG peut être très lent ou ne pas démarrer ; ce test ne prouve pas la compatibilité des capteurs, applications ou graphismes.

## Essai Android 10 x86 32 bits (facultatif)

Si l'appareil 64 bits reste figé en mode logiciel, cet essai conserve ses données et crée un second AVD nommé `PortableAndroid32`. Il télécharge une image supplémentaire de plusieurs Go. L'image 32 bits ne peut pas exécuter les applications exclusivement 64 bits. Le fonctionnement sans hyperviseur reste expérimental, non pris en charge et non vérifié sous Windows ; ce n'est pas une correction garantie.

1. Fermez l'émulateur et le panneau. Dans l'installation existante, double-cliquez sur `Preparer-32bits.bat` et acceptez les licences uniquement si vous êtes d'accord. Si le programme demande un profil matériel personnalisé, répondez `no`. Le script n'efface pas l'AVD existant.
2. Lancez `Lancer.bat`, sélectionnez **PortableAndroid32** dans la liste AVD, choisissez le mode graphique et cliquez sur **Démarrer**. Attendez plusieurs minutes ; ce mode reste très lent. Le journal est dans `.runtime/emulator.log`.
3. Pour revenir à l'appareil précédent, fermez le panneau puis choisissez **PortableAndroid** au lancement suivant. Les deux appareils ont des données séparées. Ne réinitialisez aucun AVD sans avoir sauvegardé ses données.

## Écran figé au démarrage

Le mode CPU sans hyperviseur de Google n'est pas pris en charge. Le panneau tente désormais un seul cœur émulé et propose deux modes graphiques : logiciel (par défaut) et carte du PC. Le second utilise le GPU, **pas** l'accélération CPU par hyperviseur ; les deux gardent `-accel off`. Ce sont des pistes de diagnostic, pas des corrections garanties. Fermez l'émulateur avant de changer de mode. Si le problème persiste, partagez les dernières lignes de `.runtime/emulator.log`, en masquant vos chemins et adresses réseau si vous le souhaitez.

## ADB « device offline »

Au démarrage, ADB peut être hors ligne tant que l'émulateur n'a pas fini de démarrer. Le panneau attend désormais le signal `sys.boot_completed` avant d'autoriser les commandes. En mode logiciel, l'attente peut être très longue. Si l'état ne change pas, fermez le panneau et l'émulateur, fermez Android Studio et ses émulateurs, puis relancez : un autre serveur ADB peut entrer en concurrence. Ne désactivez pas Hyper-V ou les protections Windows. Si le problème persiste, communiquez le temps d'attente, ce qui apparaît dans la fenêtre Android et les messages de la console du lanceur ; ces informations peuvent contenir des chemins personnels.

## Fermeture inattendue de l'émulateur

Le code Windows `0xC0000005` signifie une erreur d'accès mémoire dans le processus de l'émulateur ; il ne permet pas, à lui seul, d'identifier la cause. Le lanceur enregistre les messages détaillés de l'émulateur et du noyau dans `.runtime/emulator.log` (écrasé à chaque démarrage). Le fichier est créé dès le lancement ; il peut rester longtemps sans nouveaux messages si le moteur est bloqué. Dans l'Explorateur Windows, tapez directement `.runtime` dans la barre d'adresse du dossier du projet si le dossier n'est pas visible. En cas de problème, fermez le panneau et consultez ce fichier ; retirez les chemins personnels avant de partager le journal si vous le souhaitez. Les sorties et les données Android restent dans le dossier du projet. Ne supprimez pas l'AVD avant d'avoir sauvegardé vos données.

## Supprimer le projet

La préparation place le SDK, Java, Python et les téléchargements dans ce dossier. Les données Android, le profil utilisé par les processus enfants, leurs caches et fichiers temporaires sont dirigés vers `.android/` et `.runtime/` dans ce même dossier. Le panneau démarre un serveur ADB distinct sur un port local et essaie de l'arrêter à la fermeture, sans arrêter le serveur ADB habituel. Ces réglages d'environnement sont limités aux processus du projet : ils ne modifient pas les variables système.

Pour supprimer le projet, fermez d'abord Android et son panneau, puis supprimez le dossier décompressé. Cela supprime aussi toutes les applications et données Android qu'il contient. Supprimez séparément le ZIP téléchargé si vous ne le souhaitez plus. Utilisez le SDK du dossier (chemin proposé par défaut) : si vous choisissez un SDK externe, il restera à son emplacement d'origine.

**Limite importante :** nous cherchons à garder les fichiers du projet dans son dossier, mais ce prototype et les outils tiers n'ont pas été validés sous Windows. Nous ne pouvons pas garantir qu'ils ne créent aucune trace ailleurs (par exemple journaux ou historiques Windows), ni que Windows redevienne exactement comme avant. Un arrêt brutal peut laisser un processus en cours ; fermez-le avant de supprimer le dossier. Une ancienne version utilisée avant cette isolation peut déjà avoir créé des fichiers dans le profil utilisateur.

## Développement et tests

`python -m unittest discover -s tests -v` teste les commandes et validations sans SDK ni émulateur. Ces tests ne remplacent pas un essai réel sous Windows. Les outils et images ne sont pas installés automatiquement dans ce dépôt ni sur le PC de l'utilisateur.

Documentation des commandes GPS et capteurs : [console Android Emulator](https://developer.android.com/studio/run/emulator-console).

## Archive de téléchargement

Le fichier `Android-portable-Windows.zip` contient le lanceur et les scripts, **sans** le SDK, l'image Android ni les données utilisateur. Après une modification du code, régénérez-le avec `python tools/creer_zip.py` avant de publier. Décompressez l'archive dans un dossier inscriptible puis exécutez `Preparer.bat`.

### Diagnostic non destructif du disque QEMU

Fermez toutes les instances QEMU utilisant le disque, puis cliquez sur **Diagnostiquer le disque en lecture seule**. Le programme utilise `qemu-img info` et lit une copie temporaire du premier secteur invité et, pour les partitions Linux MBR valides, du début du disque jusqu’au superbloc (limité à 8 Mio) dans `.runtime/temp/` ; le rapport `.runtime/diagnostic-disque.txt` décrit la table MBR et certaines options ext, mais ne vérifie pas l’intégrité du système de fichiers, la table GPT ou la configuration GRUB. Aucun formatage ou réparation n'est effectué. Si la lecture directe d'une partition Linux est incomplète, l'outil crée une copie brute temporaire du disque dans `.runtime/temp/` (supprimée à la fin) : elle peut occuper autant d'espace que les données réellement écrites dans le disque virtuel. Le rapport indique alors la cause signalée par `qemu-img`. Les images déclarant un fichier externe sont refusées. L'outil ne peut pas empêcher un autre logiciel de modifier le disque simultanément : fermez-le avant de commencer. Les messages d'erreur peuvent contenir des chemins personnels.
