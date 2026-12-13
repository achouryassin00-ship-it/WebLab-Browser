# WebLab Browser

**Navigateur Web personnalisé moderne (Chromium) et laboratoire d'analyse réseau HTTP/1.0, HTTP/1.1, Cache, Forward Proxy, Cookies, Authentification, DNS, Connexions TCP et Diagrammes de Séquence Automatiques.**

Projet conçu et développé en application directe du cours **« Administration et création des serveurs Web »** du professeur **Mohamed Hadj Kacem** (ISIMS).

---

## Points forts

- **Véritable Navigateur Web multi-onglets** : propulsé par `QtWebEngine` (Chromium) avec navigation HTTP/HTTPS, HTML5/CSS3/JavaScript, barre d'adresse intelligente, favoris, historique SQLite et **panneau d'inspection réseau intégré**.
- **Design professionnel moderne** : inspiré de **Arc Browser**, **Brave** et **Chrome**, interface 100 % en français, barre latérale rétractable avec animation fluide, **thème sombre (*Obsidian Arc*)** et **thème clair (*Daylight Frost*)**, logo vectoriel original.
- **Laboratoire HTTP sur sockets brutes (sans Postman)** : implémentation bas niveau sur `socket` TCP et `ssl` supportant `HTTP/1.0` et `HTTP/1.1`, les 8 méthodes (`GET`, `POST`, `HEAD`, `PUT`, `DELETE`, `TRACE`, `CONNECT`, `OPTIONS`), le décodage `Transfer-Encoding: chunked`, l'édition assistée des **23+ en-têtes du cours** et l'inspection des trames brutes.
- **Générateur innovant de diagrammes de séquence automatiques** : construit dynamiquement les schémas **Client / Cache / Proxy / Serveur Web** (établissement et libération TCP, Keep-Alive, redirections 301/302, défis 401/407, Cache HIT/MISS/304) à partir des véritables événements réseau, avec **animation du trajet des paquets** et **export SVG vectoriel / PNG haute résolution**.
- **Cache HTTP pédagogique indépendant** : distingue clairement le cache interne Chromium du cache HTTP pédagogique (`HIT`, `MISS`, expiration manuelle, revalidation conditionnelle `If-Modified-Since` & `If-None-Match` → `304 Not Modified` ou `200 OK` après modification, `max-age`, `no-cache`, `no-store`, octets économisés réels).
- **Serveur Forward Proxy local (`127.0.0.1`)** : activation à chaud, authentification Basic (`407 Proxy Authentication Required` + retrait strict de `Proxy-Authorization` avant relais amont), en-tête `Via: 1.1 WebLab-Proxy`, filtrage de domaines (`403`), tunnel `CONNECT` TLS de bout en bout (sans jamais affaiblir TLS) et cache partagé côté proxy.
- **Mode Démonstration 100 % hors-ligne** : serveur HTTP local intégré reproduisant l'exercice `social.html` (`style.css`, `logo.png`, `rs.jpg`) et **17 scénarios pédagogiques exécutables en un seul clic**.
- **Administration Apache 2.4** : configurations complètes prêtes à l'emploi dans `apache/` (`VirtualHost`, `DocumentRoot`, `AccessLog`, `ErrorLog`, `.htaccess`, `htpasswd`, `htgroup`, protection par répertoires et redirections) sans altérer le système.

---

## Prérequis et Installation

- **Python** : `3.10` ou supérieur (validé sous Python `3.13.14` sur Windows).
- Installation des dépendances :

```powershell
pip install -r requirements.txt
```

---

## Lancement de l'application

Depuis la racine du projet :

```powershell
python main.py
```

Au démarrage, **WebLab Browser** lance automatiquement son serveur Web pédagogique local sur `http://127.0.0.1:18080` (ou un port libre local) et ouvre le portail d'accueil interactif.

---

## Exécution des tests automatisés

```powershell
python -m pytest
```

---

## Organisation de la documentation

| Document | Contenu |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Architecture modulaire, flux de données, choix technologiques et sécurité. |
| [GUIDE_UTILISATION.md](GUIDE_UTILISATION.md) | Manuel complet d'utilisation de chaque module et raccourcis clavier. |
| [DEMONSTRATION.md](DEMONSTRATION.md) | Scénario pas-à-pas pour présenter les 17 démonstrations et Apache 2.4. |
| [GUIDE_ORAL.md](GUIDE_ORAL.md) | Préparation à la soutenance : lien précis avec le cours, classes/méthodes et questions-réponses probables du professeur. |
| [TESTS.md](TESTS.md) | Stratégie de validation, couverture des tests Pytest et résultats réels. |
| [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) | État d'avancement vérifié fonctionnalité par fonctionnalité et limitations connues. |
