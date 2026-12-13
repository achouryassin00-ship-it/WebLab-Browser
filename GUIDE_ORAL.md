# Guide de Soutenance Orale — WebLab Browser

Ce document est conçu spécialement pour préparer la présentation et l'interrogation orale devant le professeur **Mohamed Hadj Kacem**. Il explique chaque module avec des mots simples, établit le lien exact avec les supports PDF du cours, cite les **fichiers, classes et méthodes** du code source, et prépare les **questions probables du jury** avec leurs réponses.

---

## 1. Explication simple de chaque fonctionnalité, lien avec le cours et code correspondant

### 1.1 Navigation Web Réelle (Chromium) & Inspecteur intégré
- **Avec des mots simples** : L'application intègre le moteur Web réel Chromium (le même cœur que Chrome, Brave et Arc) pour afficher les vrais sites Internet modernes (HTML5, CSS3, JavaScript, HTTPS, images) avec gestion d'onglets, historique et favoris stockés dans SQLite. En bas de l'écran, un inspecteur intercepte chaque ressource demandée par la page.
- **Rapport avec le cours** : Chapitre I (`ch1.pdf`) — rôle du client Web (navigateur) face au serveur Web, ressources composites d'une page (HTML + CSS + images) et analyse du trafic.
- **Fichiers, classes et méthodes** :
  - `weblab/browser/web_tab.py` → `BrowserTabWidget.navigate()`, `WebLabEnginePage.createWindow()`
  - `weblab/browser/interceptor.py` → `ChromiumRequestInterceptor.interceptRequest()`, `BrowserProfileController.clear_chromium_cache()`, `apply_local_proxy_to_chromium()`
  - `weblab/ui/views/browser_workspace.py` → `BrowserWorkspaceView`, `HistoryBookmarksDialog`
  - `weblab/storage/database.py` → `DatabaseManager.add_history()`, `add_bookmark()`

---

### 1.2 Moteur HTTP Bas Niveau (`HTTP/1.0` & `HTTP/1.1`) et Connexions TCP / SSL
- **Avec des mots simples** : Plutôt que d'utiliser une boîte noire ou Postman, nous avons programmé un vrai client HTTP directement au-dessus des sockets TCP (`socket`) et TLS (`ssl`). Il fabrique lui-même le texte ASCII de la requête (`METHODE URL VERSION\r\nEn-tête: Valeur\r\n\r\nCorps`) et lit les octets renvoyés par le serveur. Il garde les sockets TCP ouvertes dans un pool pour démontrer `Keep-Alive`.
- **Rapport avec le cours** : Chapitre II (`Ch2-23.pdf`, p. 47–99 et p. 178–185) :
  - Syntaxe exacte d'une requête et d'une réponse HTTP séparées par `<CRLF>`.
  - Les méthodes `GET`, `HEAD`, `POST`, `PUT`, `DELETE`, `TRACE`, `CONNECT`, `OPTIONS`.
  - Différence cruciale entre **`HTTP/1.0`** (1 connexion TCP ouverte puis fermée par fichier) et **`HTTP/1.1`** (`Connection: Keep-Alive` réutilisant la même connexion TCP pour `social.html`, `style.css`, `logo.png` et `rs.jpg`).
  - Décodage de **`Transfer-Encoding: chunked`** (lecture de la taille en hexadécimal, ignorance des commentaires après `;`, lecture jusqu'au bloc final `0`).
- **Fichiers, classes et méthodes** :
  - `weblab/core/tcp_pool.py` → `TcpConnectionPool.acquire()`, `release()`, `upgrade_to_tls()`, `close_all_idle()`
  - `weblab/core/http_engine.py` → `HttpEngine.execute()`, `_execute_single_hop()`, `_parse_http_response()`, `SocketStreamReader.read_until()`

---

### 1.3 En-têtes HTTP (23+ en-têtes gérés et expliqués) et Codes de Statut (200..504)
- **Avec des mots simples** : Chaque en-tête de requête ou de réponse et chaque code de statut HTTP est non seulement géré techniquement par notre moteur, mais aussi accompagné d'une explication claire en français directement dans l'interface.
- **Rapport avec le cours** : Chapitre II (`Ch2-23.pdf`, p. 53–71) — `Host` (obligatoire en HTTP/1.1 pour les VirtualHosts), `User-Agent`, `Accept*`, `Connection`, `Content-Type`, `Content-Length`, `Location` (301/302), `WWW-Authenticate` / `Authorization` (401), `Proxy-Authenticate` / `Proxy-Authorization` (407), `Cookie` / `Set-Cookie`, `Cache-Control`, `Expires`, `Last-Modified` / `If-Modified-Since`, `ETag` / `If-None-Match`, et familles `2xx`, `3xx`, `4xx`, `5xx`.
- **Fichiers, classes et méthodes** :
  - `weblab/core/knowledge.py` → `HTTP_HEADERS_KNOWLEDGE`, `HTTP_STATUS_KNOWLEDGE`, `explain_header()`, `explain_status()`
  - `weblab/ui/views/http_lab_view.py` → `HttpLabView`

---

### 1.4 Cache HTTP Pédagogique (HIT, MISS, Expiré, Revalidation 304 vs 200)
- **Avec des mots simples** : Avant d'envoyer une requête `GET` sur le réseau, notre moteur interroge notre propre gestionnaire de cache.
  1. Si la ressource n'y est pas → **Cache MISS** : on la télécharge (`200 OK`) et on la sauvegarde avec son `ETag`, son `Last-Modified` et sa date d'expiration (`max-age` ou `Expires`).
  2. Si elle y est et qu'elle est encore fraîche → **Cache HIT** : on la rend tout de suite en **0 ms**, avec **0 connexion TCP** et on comptabilise les **octets économisés**.
  3. Si elle est expirée (ou marquée `no-cache`) → **Revalidation** : on envoie un `GET` conditionnel contenant `If-Modified-Since` et `If-None-Match`. Si le fichier n'a pas bougé sur le serveur, le serveur renvoie **`304 Not Modified`** sans corps (économie de bande passante). S'il a changé, le serveur renvoie **`200 OK`** avec le nouveau fichier.
  4. Si `Cache-Control: no-store` est présent → interdiction totale d'enregistrer dans le cache.
- **Rapport avec le cours** : Chapitre II (`Ch2-23.pdf`, p. 80–89 et p. 100–108) et exercices TD (`CorrectionExerciceRS.pdf`).
- **Fichiers, classes et méthodes** :
  - `weblab/core/cache_manager.py` → `HttpCacheManager.lookup()`, `handle_server_response()`, `build_cached_response()`, `expire_entry_manually()`, `parse_cache_control()`
  - `weblab/ui/views/cache_view.py` → `CacheManagerView`

---

### 1.5 Forward Proxy Local (`127.0.0.1`), Code 407, Filtrage, `Via` et Tunnel `CONNECT`
- **Avec des mots simples** : Un vrai serveur intermédiaire écoute localement sur `127.0.0.1:18888`. Lorsqu'il est activé, le client envoie ses requêtes au proxy au lieu du serveur final. Le proxy peut bloquer certains domaines (`403`), demander un mot de passe (`407`), garder des pages en **cache partagé** pour tous les clients, ajouter sa signature `Via: 1.1 WebLab-Proxy`, et ouvrir un tunnel TCP `CONNECT` transparent pour le HTTPS sans jamais casser le chiffrement TLS.
- **Rapport avec le cours** : Chapitre II (`Ch2-23.pdf`, p. 109–120 et p. 207–209) — notamment la **règle d'or** de la diapositive 111–112 : *« Les en-têtes `Proxy-Authenticate` et `Proxy-Authorization` n'ont de sens que pour la communication entre le client et le proxy. Ces en-têtes ne doivent pas être transmis au serveur Web. »*
- **Fichiers, classes et méthodes** :
  - `weblab/proxy/forward_proxy.py` → `ForwardProxyServer.start()`, `_handle_client_connection()`, `_check_proxy_auth()`, `_handle_connect_tunnel()`, `is_domain_blocked()`
  - `weblab/ui/views/proxy_view.py` → `ProxyConsoleView`

---

### 1.6 Cookies & Gestion de Session
- **Avec des mots simples** : Comme HTTP est un protocole « sans mémoire » (*stateless*), le serveur envoie un en-tête `Set-Cookie` lors de la connexion (par exemple `SESSID=hkm4c; HttpOnly`). Notre gestionnaire `CookieJarManager` l'enregistre dans SQLite et vérifie à chaque requête suivante si le `Domain`, le `Path`, la date d'`Expires`/`Max-Age` et l'attribut `Secure` (HTTPS uniquement) correspondent avant d'envoyer `Cookie: SESSID=hkm4c`.
- **Rapport avec le cours** : Chapitre II (`Ch2-23.pdf`, p. 163–176) — exemple `login.cgi` (`201 Créé` + `Set-Cookie`) et compteur de visites `cookies_exemple.html`.
- **Fichiers, classes et méthodes** :
  - `weblab/core/cookie_jar.py` → `CookieJarManager.store_from_set_cookie_header()`, `get_cookies_for_url()`, `build_cookie_header()`, `expire_cookie_now()`
  - `weblab/ui/views/cookies_auth_view.py` → `CookiesAndAuthView`

---

### 1.7 Résolution DNS Réelle
- **Avec des mots simples** : Traduit un nom de domaine lisible par l'humain (`www.wikipedia.org`) en adresses numériques IPv4 (`A`) et IPv6 (`AAAA`), cherche le nom inverse (`PTR`), affiche le `FQDN` (terminé par un point `.`) et le `TLD`, et chronomètre la durée exacte en millisecondes.
- **Rapport avec le cours** : Chapitre II (`Ch2-23.pdf`, p. 212–249) — arborescence DNS, `FQDN`, `TLD` et enregistrements `RR` (`A`, `AAAA`, `CNAME`, `MX`, `NS`, `PTR`, `SOA`).
- **Fichiers, classes et méthodes** :
  - `weblab/core/dns_resolver.py` → `DnsResolver.resolve()`, `extract_hostname()`
  - `weblab/ui/views/dns_tcp_view.py` → `DnsTcpStatusView`

---

### 1.8 Fonctionnalité Innovante : Diagrammes de Séquence Automatiques Animés
- **Avec des mots simples** : À chaque échange réel, le moteur enregistre des objets `SequenceEvent` horodatés. Le module `diagrams` dessine alors automatiquement les 4 colonnes **Client**, **Cache**, **Proxy** et **Serveur Web** avec les flèches rouges d'**Établissement TCP** et de **Libération TCP** exactement dans l'esprit des corrigés du professeur (`CorrectionExerciceRS.pdf`), anime une bille lumineuse qui suit le trajet des paquets, et permet d'exporter le schéma en **SVG** ou **PNG**.
- **Fichiers, classes et méthodes** :
  - `weblab/diagrams/sequence_builder.py` → `build_diagram_model()`, `render_diagram_to_svg()`, `save_diagram_svg()`
  - `weblab/diagrams/diagram_widget.py` → `SequenceCanvas._paint_diagram()`, `render_to_png()`, `SequenceDiagramWidget.start_animation()`

---

### 1.9 Serveur Local de Démonstration & Administration Apache 2.4
- **Avec des mots simples** : Un serveur HTTP/1.1 multi-threadé intégré démarre sur `127.0.0.1:18080` pour que les **17 scénarios** et la page `social.html` fonctionnent même sans Wi-Fi le jour de la soutenance. En parallèle, le dossier `apache/` fournit une vraie configuration **Apache 2.4** (`VirtualHost`, `DocumentRoot`, `AccessLog`, `ErrorLog`, `.htaccess`, `htpasswd`, `htgroup`, protection des répertoires `Admin`, `Chef`, `Emp`).
- **Rapport avec le cours** : `Exercice.pdf`, `CorrectionExerciceRS.pdf`, `Ch3-23.pdf` et `Exercice2017+.pdf`.
- **Fichiers, classes et méthodes** :
  - `weblab/demo_server/demo_http_server.py` → `DemoHttpServer._dispatch()`, `_serve_course_static_resource()`, `mutate_social_resource()`, `_respond_chunked()`
  - `weblab/demo_server/scenarios.py` → `ScenarioRunner.run()`, `SCENARIOS_CATALOG`
  - `apache/httpd-weblab-vhost.conf`, `apache/.htaccess`, `apache/htpasswd.example`, `apache/htgroup.example`

---

## 2. Questions Probables du Professeur Mohamed Hadj Kacem & Réponses Prêtes

### Q1. « Quelle est l'amélioration majeure apportée par HTTP/1.1 par rapport à HTTP/1.0 au niveau TCP, et comment votre application la prouve-t-elle ? »
**Réponse :** L'amélioration majeure est l'introduction des **connexions persistantes (`Connection: Keep-Alive`)** par défaut en HTTP/1.1. En HTTP/1.0, le client ouvre une nouvelle connexion TCP pour chaque ressource (`social.html`, puis `style.css`, puis `logo.png`, puis `rs.jpg`), soit **4 établissements et 4 fermetures TCP**. En HTTP/1.1, `TcpConnectionPool.acquire()` réutilise **1 seule connexion TCP** pour les 4 requêtes (`1 ouverte, 3 réutilisées`), ce qui réduit la latence réseau, le nombre de paquets SYN/ACK et la charge CPU du serveur. Le bouton **« Comparer HTTP/1.0 et HTTP/1.1 »** le mesure en direct sur de vraies sockets.

### Q2. « Quelle est la différence exacte entre les codes 401 et 407, ainsi qu'entre leurs en-têtes ? »
**Réponse :**
- **`401 Unauthorized`** vient du **serveur Web final** qui protège une ressource. Il envoie le défi `WWW-Authenticate: Basic realm="isims"`, et le client répond avec `Authorization: Basic Base64(login:pass)`.
- **`407 Proxy Authentication Required`** vient du **serveur Proxy intermédiaire** avant tout accès au réseau. Il envoie `Proxy-Authenticate: Basic realm="private"`, et le client répond avec `Proxy-Authorization: Basic Base64(login:pass)`.
- **Point crucial implémenté dans `ForwardProxyServer` (lignes 295–302)** : une fois validé, le proxy **supprime obligatoirement `Proxy-Authorization`** avant de transmettre la requête au serveur Web final. Nous avons même un test automatisé avec la méthode `TRACE` qui le prouve !

### Q3. « Pourquoi dit-on que l'authentification Basic n'offre aucune confidentialité si on est en HTTP simple ? »
**Réponse :** Parce que Basic ne chiffre pas le mot de passe : il encode simplement `utilisateur:mot_de_passe` en **Base64**, qui est réversible instantanément par n'importe qui interceptant la trame réseau. C'est pourquoi en production elle doit impérativement être encapsulée dans un canal chiffré **HTTPS (TLS)**.

### Q4. « Quelle est la différence entre un Cache HIT direct et une réponse 304 Not Modified ? »
**Réponse :**
- Lors d'un **Cache HIT**, la ressource en cache est encore dans sa durée de validité (`max-age` ou `Expires`). Le client ne contacte **pas du tout** le serveur Web (**0 connexion TCP, 0 octet sur le réseau**).
- Lors d'un **`304 Not Modified`**, la ressource en cache est **expirée** (ou accompagnée de `Cache-Control: no-cache`). Le client ouvre une connexion vers le serveur et envoie un **GET conditionnel** avec `If-Modified-Since` et/ou `If-None-Match`. Le serveur vérifie que le fichier n'a pas changé et répond uniquement avec les en-têtes `304 Not Modified` **sans renvoyer le corps du fichier**, ce qui économise le transfert des images ou pages lourdes.

### Q5. « Quelle est la différence entre `Cache-Control: no-cache` et `Cache-Control: no-store` ? »
**Réponse :** Contrairement à une idée reçue, **`no-cache`** autorise le stockage dans le cache mais interdit de réutiliser la copie sans **revalidation préalable** auprès du serveur (via `If-None-Match` / `If-Modified-Since`). En revanche, **`no-store`** interdit strictement d'écrire la moindre copie de la réponse en mémoire ou sur disque (utilisé pour les données bancaires ou sensibles).

### Q6. « Comment fonctionne `Transfer-Encoding: chunked` et pourquoi existe-t-il en HTTP/1.1 ? »
**Réponse :** Pour garder une connexion `Keep-Alive` ouverte, le client doit savoir exactement où se termine la réponse. Pour un fichier statique, `Content-Length` suffit. Mais pour une page générée dynamiquement (comme `choix.php` dans le cours), le serveur ne connaît pas la taille finale à l'avance. Avec `Transfer-Encoding: chunked`, il envoie les données par morceaux précédés chacun de leur taille en **hexadécimal** sur une ligne, et termine par un bloc de taille `0` suivi d'une ligne vide (`0\r\n\r\n`). Notre méthode `HttpEngine._parse_http_response()` le décode bloc par bloc.

### Q7. « Comment votre Forward Proxy gère-t-il le HTTPS sans casser la sécurité TLS ? »
**Réponse :** Pour une URL `https://`, le client envoie au proxy `CONNECT hote:443 HTTP/1.1`. Dans `ForwardProxyServer._handle_connect_tunnel()`, le proxy ouvre une simple socket TCP vers `hote:443`, répond `HTTP/1.1 200 Connection Established`, puis relaie les octets chiffrés de façon purement transparente avec `select.select()`. Le handshake TLS (`ssl.create_default_context()`) se fait **de bout en bout entre le client et le vrai serveur Web**, sans faux certificat ni désactivation de la vérification SSL.

### Q8. « Quelle différence faites-vous entre le cache de Chromium et votre cache HTTP personnalisé ? »
**Réponse :** Le cache interne de Chromium (`QtWebEngine`) est géré nativement en C++ pour l'affichage rapide des onglets Web, mais il est opaque. Nous avons donc développé `HttpCacheManager` en Python + SQLite pour le moteur HTTP pédagogique afin d'exposer chaque entrée, son `ETag`, son `Last-Modified`, son `TTL`, de permettre l'expiration manuelle d'une ressource précise et de mesurer au bit près les octets économisés. L'interface propose d'ailleurs deux boutons distincts pour vider l'un sans toucher à l'autre.

### Q9. « À quoi servent les attributs `Secure` et `HttpOnly` d'un cookie ? »
**Réponse :**
- **`Secure`** : interdit au client d'envoyer le cookie sur une connexion non chiffrée `http://` ; il n'est transmis que sur `https://` (vérifié dans `CookieJarManager.get_cookies_for_url()`).
- **`HttpOnly`** : empêche les scripts JavaScript de la page (`document.cookie`) de lire le cookie de session, ce qui protège l'identifiant `SESSID` contre le vol de session par attaque XSS, tout en continuant de l'envoyer normalement dans l'en-tête HTTP `Cookie:`.

### Q10. « Qu'est-ce qu'un FQDN et quels sont les principaux Resource Records (RR) DNS vus en cours ? »
**Réponse :** Un **FQDN** (*Fully Qualified Domain Name*) est le nom de domaine complet et absolu d'une machine dans l'arbre DNS jusqu'à la racine, terminé par un **point final** (ex. `www.isims.com.`). Les enregistrements étudiés sont : **`A`** (nom → IPv4 32 bits), **`AAAA`** (nom → IPv6 128 bits), **`CNAME`** (alias vers nom canonique), **`MX`** (serveur mail SMTP avec priorité numérique où le plus petit chiffre est prioritaire), **`NS`** (serveur DNS faisant autorité), **`PTR`** (résolution inverse IP → nom) et **`SOA`** (paramètres d'autorité de zone : *Serial, Refresh, Retry, Expire, Minimum*).

### Q11. « Sous Apache 2.4, comment autoriser ou interdire un fichier `.htaccess` dans un répertoire, et comment limiter les méthodes HTTP ? »
**Réponse :** Dans un bloc `<Directory "...">`, la directive **`AllowOverride All`** autorise la prise en compte du fichier `.htaccess`, tandis que **`AllowOverride None`** l'interdit complètement (comme pour le dossier `Emp` de l'Examen 2017). Pour restreindre les méthodes HTTP par utilisateur ou par groupe, on utilise `<Limit GET POST>` avec `Require group Emp` (et `<LimitExcept GET POST>` avec `Require all denied`). Tout cela est illustré dans notre fichier `apache/httpd-weblab-vhost.conf`.

### Q12. « Vos diagrammes de séquence et vos statistiques du tableau de bord sont-ils simulés ? »
**Réponse :** Non, jamais. Chaque flèche d'un diagramme provient d'un objet `SequenceEvent` créé au moment exact où une socket TCP s'ouvre, se réutilise ou se ferme, où un cache répond HIT/MISS, ou lorsqu'une trame HTTP est réellement lue sur la socket. De même, tous les chiffres du Tableau de bord sont calculés en direct à partir de SQLite, de `TcpConnectionPool`, de `HttpCacheManager`, de `ForwardProxyServer` et de `DnsResolver`.
