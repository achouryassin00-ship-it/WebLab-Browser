# Scénario de Démonstration Pas-à-Pas — WebLab Browser

Ce guide propose un **parcours de démonstration fluide de 8 à 10 minutes** couvrant toutes les exigences du cahier des charges, réalisable **avec ou sans connexion Internet**.

---

## Étape 1 — Découverte du design & Navigation Web réelle (1 min 30)

1. Lancer l'application :
   ```powershell
   python main.py
   ```
2. Montrer le design moderne : logo original **WebLab**, barre latérale rétractable avec animation fluide (cliquer sur l'icône en haut de la barre latérale), et bascule instantanée entre le **Thème Sombre** et le **Thème Clair** (bouton en bas à gauche).
3. Sur le portail local affiché dans l'onglet Chromium, cliquer sur **« Ouvrir social.html »** :
   - La page de l'exercice du professeur (`social.html`, `style.css`, `logo.png`, `rs.jpg`) s'affiche.
   - Montrer en bas dans l'**Inspecteur Réseau Intégré** les 4 ressources capturées en direct.
4. *(Si Internet est actif)* Ouvrir un nouvel onglet (`+` ou `Ctrl+T`), taper `https://fr.wikipedia.org`, l'ajouter aux **Favoris** (étoile dorée ★) et ouvrir la fenêtre **Historique & Favoris**.
5. Revenir sur l'onglet `social.html` et cliquer sur le bouton bleu **« Analyser HTTP + Diagramme »** : l'application bascule automatiquement vers le **diagramme de séquence animé** montrant l'échange complet !

---

## Étape 2 — Démonstrations Pédagogiques en 1 Clic & Diagrammes Animés (3 min)

Ouvrir la section **Démos & Cours** dans la barre latérale :

1. Cliquer sur **`▶ Tester GET`** :
   - Montrer sur le diagramme l'**Établissement TCP** en rouge, suivi des 4 requêtes `GET` (`social.html`, `style.css`, `logo.png`, `rs.jpg`) utilisant la **même connexion Keep-Alive** (flèches cyan pointillées), puis la **Libération TCP** en rouge à la fin — identique au corrigé `CorrectionExerciceRS.pdf` (Q1) !
2. Cliquer sur **`▶ Comparer HTTP/1.0 et HTTP/1.1`** :
   - Montrer le tableau comparatif mesuré : **4 connexions TCP ouvertes en HTTP/1.0** contre **1 seule connexion TCP ouverte (et 3 réutilisations) en HTTP/1.1**.
3. Enchaîner le cycle complet du **Cache HTTP** :
   - **`▶ Tester Cache MISS`** → `200 OK` téléchargé et stocké.
   - **`▶ Tester Cache HIT`** → servi instantanément par la colonne **Cache**, **0 connexion TCP ouverte**, octets économisés incrémentés.
   - **`▶ Tester 304`** → cache expiré, envoi de `If-Modified-Since` et `If-None-Match`, réponse **`304 Not Modified`** sans corps.
   - **`▶ Tester une ressource modifiée`** → le serveur modifie réellement `social.html` (nouvel `ETag`), et renvoie **`200 OK`** avec la nouvelle version.
4. Cliquer sur **`▶ Tester une redirection 302`** puis **`▶ Tester une redirection 301`** :
   - Montrer l'en-tête `Location: .../exercices/social.html` suivi automatiquement par la seconde requête `GET`.
5. Cliquer sur **`▶ Tester une authentification 401`** puis **`▶ Tester une authentification proxy 407`** :
   - Sur le schéma `407`, pointer comment la 1ère requête s'arrête sur la colonne **Proxy** (`407 Proxy Authentication Required`), puis comment la 2e requête authentifiée est relayée par le **Proxy** vers le **Serveur Web** avec `Via: 1.1 WebLab-Proxy` et sans `Proxy-Authorization` !
6. Dans la barre d'outils du diagramme, cliquer sur **`SVG`** ou **`PNG`** pour démontrer l'exportation graphique.

---

## Étape 3 — Laboratoire HTTP & Décodage Chunked (1 min 30)

Ouvrir **Laboratoire HTTP** :

1. Dans **« Exemples rapides du cours... »**, choisir **`POST /choix.php (Formulaire + Chunked)`** puis cliquer sur **« Envoyer la requête HTTP »**.
2. Dans l'onglet **Trames Brutes TCP/HTTP**, montrer les tailles de blocs en hexadécimal (`Transfer-Encoding: chunked`) suivies du bloc final `0`, puis basculer sur **Corps Décodé** et **En-têtes Réponse Expliqués**.
3. Dans la liste des en-têtes à gauche, sélectionner `Cache-Control` ou `If-Modified-Since` pour montrer l'encadré d'aide pédagogique du cours.

---

## Étape 4 — Console Cache, Proxy, Cookies, DNS/Statuts & Tableau de bord (2 min)

1. **Cache HTTP** : montrer les ressources stockées, cliquer sur **« Expirer »** sur une ligne pour la faire passer de `FRAIS (HIT)` à `EXPIRÉ`, et signaler le bouton séparé **« Vider le cache interne Chromium »**.
2. **Serveur Proxy** : démarrer le proxy, cliquer sur **`▶ Tester Domaine Filtré (403 Forbidden)`** sur `malware-test.example` et montrer la ligne `403` dans le journal du proxy.
3. **Cookies & Auth** : montrer les cookies `SESSID` (`HttpOnly=Oui`), `visites` et `utilisateur`, et l'onglet **Comparateur 401 vs 407**.
4. **DNS, TCP & Statuts** : résoudre `localhost` (ou `fr.wikipedia.org`), montrer les onglets **Connexions TCP** et **Codes de Statut HTTP (200..504)** en cliquant sur **`Tester 409`** ou **`Tester 503`**.
5. **Tableau de bord** & **Logs & Apache 2.4** : conclure sur les graphiques de statistiques réelles, le journal au format **Apache Combined Log** et la consultation de `httpd-weblab-vhost.conf` et `.htaccess`.
