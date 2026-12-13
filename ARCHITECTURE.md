# Architecture Logicielle — WebLab Browser

## 1. Philosophie et justification de la pile technologique

Le projet adopte une architecture **hybride à double moteur** afin de concilier navigation Web moderne réelle et transparence protocolaire totale :

1. **Moteur de rendu Web (`PySide6` + `QtWebEngine` / Chromium)** : assure une navigation réelle sur Internet (HTTP/HTTPS, HTML5, CSS3, JavaScript moderne, images, cookies, onglets) tout en interceptant le flux via `QWebEngineUrlRequestInterceptor`.
2. **Moteur HTTP bas niveau sur sockets brutes (`socket` + `ssl`)** : contrairement aux bibliothèques de haut niveau qui masquent le protocole, `HttpEngine` et `TcpConnectionPool` manipulent directement les sockets TCP et TLS. Cela permet :
   - de choisir explicitement entre **`HTTP/1.0`** et **`HTTP/1.1`** ;
   - d'observer et mesurer réellement l'ouverture, la **réutilisation `Keep-Alive`** et la fermeture des sockets TCP ;
   - de décoder manuellement `Transfer-Encoding: chunked` tout en conservant l'aperçu hexadécimal sur le fil ;
   - de capturer **chaque événement réseau réel** dans l'ordre chronologique exact pour alimenter le générateur de diagrammes de séquence.
3. **Persistance locale (`SQLite` en mode `WAL`)** : stocke de manière thread-safe l'historique, les favoris, les cookies, le cache HTTP pédagogique, l'historique DNS et les journaux d'accès au format Apache Combined Log.

---

## 2. Découpage modulaire du projet

```
WebLab-Browser/
├── main.py                              # Point d'entrée de l'application desktop
├── assets/
│   └── logo.svg                         # Logo vectoriel original WebLab Browser
├── apache/                              # Configurations Apache 2.4 facultatives (Ch. III & Examen 2017)
│   ├── httpd-weblab-vhost.conf
│   ├── .htaccess
│   ├── htpasswd.example
│   ├── htgroup.example
│   └── README_APACHE.md
├── weblab/
│   ├── config.py                        # Constantes, ports locaux (127.0.0.1), identifiants démo, garde-fous
│   ├── models/
│   │   └── network_models.py            # Structures typées : HttpRequestData, HttpResponseData, ExchangeTrace, SequenceEvent...
│   ├── storage/
│   │   └── database.py                  # Gestionnaire SQLite thread-safe (WAL + RLock)
│   ├── logs/
│   │   └── logger.py                    # Journalisation temps réel + formateur Apache Combined Log
│   ├── core/
│   │   ├── knowledge.py                 # Base pédagogique (23+ en-têtes HTTP, 19+ codes HTTP, 7 types DNS RR)
│   │   ├── dns_resolver.py              # Résolution DNS réelle (IPv4 A, IPv6 AAAA, PTR, FQDN, TLD, latence ms)
│   │   ├── cookie_jar.py                # Tiroir à cookies (Set-Cookie, Cookie, Domain, Path, Expires, Secure, HttpOnly)
│   │   ├── cache_manager.py             # Cache HTTP pédagogique (HIT, MISS, Expiré, Revalidation 304/200, max-age, no-cache, no-store)
│   │   ├── tcp_pool.py                  # Pool de sockets TCP & SSL/TLS avec suivi de réutilisation Keep-Alive
│   │   └── http_engine.py               # Moteur HTTP/1.0 & 1.1 sur sockets brutes + parseur sous-ressources HTML
│   ├── proxy/
│   │   └── forward_proxy.py             # Serveur Forward Proxy local (407 Basic Auth, Via, Filtrage 403, Tunnel CONNECT TLS, Cache partagé)
│   ├── demo_server/
│   │   ├── static/                      # Ressources de l'exercice social.html, style.css, logo.png, rs.jpg
│   │   ├── assets_gen.py                # Génération déterministe des images PNG/JPEG de démonstration
│   │   ├── demo_http_server.py          # Serveur Web HTTP/1.1 local multi-threadé hors-ligne
│   │   └── scenarios.py                 # Orchestrateur des 17 scénarios pédagogiques en 1 clic
│   ├── diagrams/
│   │   ├── sequence_builder.py          # Transformation fidèle ExchangeTrace -> Modèle de séquence & Export SVG
│   │   └── diagram_widget.py            # Canevas QPainter interactif, animation 40 FPS et Export PNG HiDPI
│   ├── browser/
│   │   ├── interceptor.py               # Profil Chromium, distinction Cache Chromium vs WebLab, routage Proxy
│   │   └── web_tab.py                   # Onglet QWebEngineView avec barre de progression et gestion popups
│   └── ui/
│       ├── theme.py                     # Palettes et feuilles QSS Sombre (Obsidian Arc) & Clair (Daylight Frost)
│       ├── icons.py                     # Rendu vectoriel SVG haute densité (HiDPI)
│       ├── main_window.py               # Fenêtre principale orchestrant les 10 espaces
│       ├── widgets/                     # Sidebar rétractable animée, Barre d'adresse, Tiroir Inspecteur
│       └── views/                       # Les 10 vues fonctionnelles de l'application
└── tests/                               # Suite automatisée Pytest + pytest-qt (17 tests couvrant tous les modules)
```

---

## 3. Flux d'un échange HTTP dans le moteur pédagogique

```
[Interface Utilisateur / Scénario]
        │
        ▼
   HttpEngine.execute()
        │
        ├─► 1. Vérification sécurité (PUT/DELETE/TRACE/CONNECT limités à 127.0.0.1 par défaut)
        ├─► 2. CookieJarManager : injection automatique de Cookie: si éligible (Domain/Path/Secure/Expiration)
        ├─► 3. HttpCacheManager.lookup() :
        │         ├── Frais ──────────────► Retour immédiat Cache HIT (0 octet réseau, 0 socket TCP)
        │         ├── Expiré / no-cache ──► Ajout If-Modified-Since & If-None-Match (Revalidation)
        │         └── Absent ─────────────► Cache MISS
        ├─► 4. TcpConnectionPool.acquire() :
        │         ├── Socket Keep-Alive disponible ──► Réutilisation TCP (connections_reused + 1)
        │         └── Sinon ─────────────────────────► Nouvelle connexion TCP (+ Handshake TLS vérifié si HTTPS)
        ├─► 5. Traversée optionnelle de ForwardProxyServer (127.0.0.1:18888) :
        │         ├── Contrôle 407 Proxy-Authenticate / Retrait strict de Proxy-Authorization vers l'origine
        │         ├── Contrôle filtrage domaines (403) & Cache partagé Proxy
        │         └── Ajout Via: 1.1 WebLab-Proxy (ou tunnel TCP CONNECT transparent pour HTTPS)
        ├─► 6. Réception & Décodage (Content-Length / Transfer-Encoding: chunked / gzip)
        ├─► 7. Mise à jour Cookies (Set-Cookie) + Cache HTTP (Stockage 200 ou fusion 304 Not Modified)
        └─► 8. Génération de ExchangeTrace ──► SequenceDiagramWidget (Animation + Export SVG/PNG) & SQLite Logs
```

---

## 4. Garanties de sécurité intégrées

- **Écoute strictement locale** : `DemoHttpServer` et `ForwardProxyServer` écoutent exclusivement sur `127.0.0.1` (aucune exposition sur le réseau local ou externe).
- **Intégrité TLS/SSL totale** : toutes les connexions HTTPS utilisent `ssl.create_default_context()` avec vérification des certificats. Lorsqu'un flux HTTPS traverse le Forward Proxy local, celui-ci établit un pur tunnel TCP `CONNECT` de bout en bout sans aucune interception MITM ni désactivation TLS.
- **Confinement des méthodes sensibles** : les méthodes `PUT`, `DELETE`, `CONNECT` et `TRACE` sont bloquées par défaut vers tout hôte externe non local (`PermissionError`).
