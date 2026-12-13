# Guide d'Utilisation — WebLab Browser

## 1. Démarrage rapide

```powershell
pip install -r requirements.txt
python main.py
```

L'interface s'ouvre entièrement en français sur le **Navigateur Web**, connecté au portail local `http://127.0.0.1:18080/`.

### Raccourcis clavier

| Raccourci | Action |
|---|---|
| `Ctrl + T` | Ouvrir un nouvel onglet de navigation |
| `Ctrl + L` | Sélectionner la barre d'adresse |
| `F5` | Actualiser l'onglet actif |
| `F12` | Afficher / Masquer le panneau d'inspection réseau intégré |
| `Ctrl + Shift + T` | Basculer entre le **Thème Sombre** et le **Thème Clair** |

---

## 2. Présentation des 10 espaces de la barre latérale

### 2.1 Navigateur Web
- Naviguez sur Internet (`https://fr.wikipedia.org`, `https://example.com`, recherches Web) ou sur les pages pédagogiques locales (`http://127.0.0.1:18080/exercice/social.html`).
- Utilisez les boutons **Précédent**, **Suivant**, **Actualiser**, **Accueil**, **Étoile (Favoris)**, **Horloge (Historique & Favoris)** et **`+` (Nouvel onglet)**.
- Cliquez sur **« Analyser HTTP + Diagramme »** dans la barre supérieure pour capturer la page courante et toutes ses sous-ressources avec le moteur HTTP bas niveau et visualiser immédiatement son diagramme de séquence animé.
- En bas de la fenêtre, l'**Inspecteur Réseau Intégré** liste les requêtes en temps réel et explique en français les en-têtes et codes HTTP.

### 2.2 Laboratoire HTTP
- Choisissez la méthode (`GET`, `POST`, `HEAD`, `PUT`, `DELETE`, `TRACE`, `CONNECT`, `OPTIONS`) et la version (`HTTP/1.1` ou `HTTP/1.0`).
- Utilisez la liste **« Exemples rapides du cours... »** en haut à droite pour pré-remplir instantanément un cas d'étude.
- Dans **En-têtes de Requête**, sélectionnez n'importe lequel des **23+ en-têtes du cours** pour lire sa fiche pédagogique et l'insérer.
- Consultez à droite les **Trames Brutes TCP/HTTP** (incluant les tailles hexadécimales lors d'un `Transfer-Encoding: chunked`), les **En-têtes Réponse Expliqués** et le **Corps Décodé**.

### 2.3 Démos & Cours (17 scénarios hors-ligne)
- Cliquez sur n'importe lequel des **17 boutons** à gauche (`Tester GET`, `Tester HEAD`, `Tester POST`, `Tester PUT`, `Tester DELETE`, `Tester une redirection 301`, `Tester une redirection 302`, `Tester une erreur 404`, `Tester Cache MISS`, `Tester Cache HIT`, `Tester 304`, `Tester une ressource modifiée`, `Tester une authentification 401`, `Tester une authentification proxy 407`, `Comparer HTTP/1.0 et HTTP/1.1`, `Tester les cookies`, `Tester DNS`).
- Le résumé détaillé et le **diagramme de séquence animé** s'affichent immédiatement à droite.

### 2.4 Diagrammes Réseau
- Sélectionnez n'importe quel échange observé durant la session.
- Pilotez l'animation avec **▶ Animer**, **⏮ Préc.**, **Suiv. ⏭**, **Tout**, la vitesse (`0.5x`, `1x`, `2x`) et le zoom (`−` / `+`).
- Cliquez sur une flèche pour inspecter sa trame brute en bas de l'écran.
- Exportez le schéma en **SVG vectoriel** ou en **PNG haute résolution**.

### 2.5 Cache HTTP
- Observez en direct les compteurs **Cache HIT**, **Cache MISS**, **Revalidations 304**, **Taux d'efficacité** et **Données économisées**.
- Testez en un clic `max-age=15s`, `no-cache` et `no-store`.
- Sélectionnez une entrée pour l'**Expirer manuellement** (afin de provoquer un `GET` conditionnel `304 Not Modified` au prochain accès) ou la **Supprimer**.
- Le bouton **« Vider le cache interne Chromium »** permet de purger le cache du navigateur WebEngine indépendamment du cache HTTP pédagogique.

### 2.6 Serveur Proxy
- Démarrez le **Forward Proxy local** sur `127.0.0.1:18888`.
- Activez au choix le routage du **Moteur HTTP** et/ou du **Navigateur Chromium**, l'**Authentification Basic (Code 407)** et le **Cache partagé côté Proxy**.
- Ajoutez ou retirez des domaines dans la liste de filtrage (`403 Forbidden`) et consultez les journaux du proxy en direct.

### 2.7 Cookies & Auth
- **Onglet Cookies** : créez, modifiez, expirez ou supprimez des cookies en contrôlant `Domain`, `Path`, `Validité`, `Secure` et `HttpOnly`.
- **Onglet Comparateur 401 vs 407** : testez côte à côte l'authentification auprès du serveur Web (`401` / `WWW-Authenticate` / `Authorization`) et auprès du proxy (`407` / `Proxy-Authenticate` / `Proxy-Authorization`).

### 2.8 DNS, TCP & Statuts
- **DNS** : résolvez un domaine réel, visualisez ses adresses IPv4 (`A`), IPv6 (`AAAA`), son pointeur inverse (`PTR`), son `FQDN`, son `TLD`, le temps en millisecondes et le mémo des enregistrements `A`, `AAAA`, `CNAME`, `MX`, `NS`, `PTR`, `SOA`.
- **Connexions TCP** : lancez le comparatif réel `HTTP/1.0` (4 connexions TCP) vs `HTTP/1.1 Keep-Alive` (1 seule connexion TCP réutilisée) et suivez chaque ouverture/réutilisation/fermeture de socket.
- **Codes de Statut HTTP** : consultez l'explication des codes `200` à `504` et cliquez sur **« Tester `<code>` »** pour recevoir la réponse réelle depuis le serveur local.

### 2.9 Tableau de bord & 2.10 Logs & Apache 2.4
- Le **Tableau de bord** synthétise les statistiques réelles de la session sous forme de cartes KPI et de graphiques.
- **Logs & Apache 2.4** affiche et exporte les journaux au format **Apache Combined Log**, et permet d'explorer les fichiers de configuration Apache 2.4 fournis dans le dossier `apache/`.
