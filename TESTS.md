# Stratégie et Résultats des Tests — WebLab Browser

## 1. Commande d'exécution

Depuis la racine du projet :

```powershell
python -m pytest
```

Tous les tests s'exécutent de manière **100 % isolée et déterministe** (base SQLite temporaire dans `tmp_path`, serveur Web pédagogique local et serveur Forward Proxy démarrés sur des ports éphémères libres sur `127.0.0.1`), sans aucune dépendance à Internet ni à Postman.

---

## 2. Couverture détaillée des suites de tests (`tests/`)

| Fichier de test | Fonctionnalités réellement vérifiées | Statut |
|---|---|---|
| `tests/test_http_engine_and_tcp.py` | • Méthodes `GET`, `HEAD` (corps vide), `POST` + décodage `Transfer-Encoding: chunked`, `PUT`, `DELETE`, `TRACE`, `OPTIONS`.<br>• Comparaison réelle `HTTP/1.0` (4 connexions TCP ouvertes pour `social.html` + 3 sous-ressources) vs `HTTP/1.1 Keep-Alive` (1 connexion TCP ouverte, 3 réutilisations).<br>• Suivi automatique des redirections `301` et `302` via `Location`.<br>• Garde-fou de sécurité bloquant par défaut `PUT`, `DELETE`, `TRACE`, `CONNECT` vers des hôtes externes. | ✅ `PASSED` |
| `tests/test_cache_manager.py` | • Cycle complet : `Cache MISS` (`200 OK`) → `Cache HIT` (0 connexion TCP, `bytes_saved > 0`) → Expiration manuelle → Revalidation `304 Not Modified` → Modification de la ressource sur le serveur → `200 OK` (`MODIFIED_200`).<br>• Respect strict des directives `Cache-Control: no-store` et `Cache-Control: no-cache`. | ✅ `PASSED` |
| `tests/test_forward_proxy.py` | • Relais HTTP réel via le Forward Proxy local, injection de `Via: 1.1 WebLab-Proxy` et fonctionnement du **Cache partagé côté Proxy**.<br>• Défi `407 Proxy Authentication Required` (`Proxy-Authenticate: Basic`), authentification `Proxy-Authorization`, et preuve via `TRACE` que **`Proxy-Authorization` est supprimé par le Proxy avant d'atteindre le Serveur Web**.<br>• Filtrage de domaine interdit (`403 Forbidden`) et ouverture de tunnel TCP `CONNECT` (`200 Connection Established`). | ✅ `PASSED` |
| `tests/test_cookies_and_auth.py` | • Réception de `Set-Cookie`, renvoi automatique de `Cookie`, respect de `Domain`, `Path`, `Expiration`, `Secure` (envoyé sur `https://`, bloqué sur `http://`) et `HttpOnly` (envoyé sur HTTP, masqué pour JavaScript).<br>• Authentification serveur `401 Unauthorized` (`WWW-Authenticate: Basic realm="isims"`) puis succès `200 OK` avec `Authorization: Basic` (`mohamed:hkm4c`). | ✅ `PASSED` |
| `tests/test_dns_and_status.py` | • Résolution DNS réelle de `localhost` (IPv4/IPv6, FQDN, TLD, chronométrage ms).<br>• Vérification des fiches pédagogiques en français des **23 en-têtes obligatoires**.<br>• Test réseau réel des **19 codes de statut obligatoires** (`200, 201, 202, 204, 301, 302, 304, 400, 401, 403, 404, 405, 407, 408, 409, 500, 502, 503, 504`) sur le serveur local. | ✅ `PASSED` |
| `tests/test_scenarios_and_diagrams.py` | • Exécution complète hors-ligne des **17 scénarios pédagogiques** via `ScenarioRunner` sans erreur.<br>• Génération de `SequenceDiagramModel` et vérification des exports **SVG vectoriel** et **PNG haute résolution**. | ✅ `PASSED` |
| `tests/test_ui_main_window.py` | • Démarrage complet de `WebLabMainWindow` (`pytest-qt`), navigation à travers les **10 sections** de la barre latérale, bascule **Thème Sombre / Thème Clair**, animation de réduction de la barre latérale et arrêt propre des services. | ✅ `PASSED` |

---

## 3. Résultat réel d'exécution Pytest

```text
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.6.0
PySide6 6.12.1 -- Qt runtime 6.12.1 -- Qt compiled 6.12.1
collected 17 items

tests/test_cache_manager.py::test_cache_miss_hit_304_and_modified_200 PASSED [  5%]
tests/test_cache_manager.py::test_cache_control_no_store_and_no_cache PASSED [ 11%]
tests/test_cookies_and_auth.py::test_cookies_lifecycle_secure_httponly_path_and_expiration PASSED [ 17%]
tests/test_cookies_and_auth.py::test_server_authentication_401_vs_authorized_200 PASSED [ 23%]
tests/test_dns_and_status.py::test_real_dns_resolution_localhost PASSED  [ 29%]
tests/test_dns_and_status.py::test_all_23_required_headers_explained PASSED [ 35%]
tests/test_dns_and_status.py::test_all_19_required_status_codes_live_and_explained PASSED [ 41%]
tests/test_forward_proxy.py::test_proxy_relay_via_header_and_shared_cache PASSED [ 47%]
tests/test_forward_proxy.py::test_proxy_auth_407_and_header_stripping_rule PASSED [ 52%]
tests/test_forward_proxy.py::test_proxy_domain_filtering_403_and_connect_tunnel PASSED [ 58%]
tests/test_http_engine_and_tcp.py::test_all_http_methods_and_chunked PASSED [ 64%]
tests/test_http_engine_and_tcp.py::test_http10_vs_http11_keep_alive_tcp_reuse PASSED [ 70%]
tests/test_http_engine_and_tcp.py::test_redirects_301_and_302_followed PASSED [ 76%]
tests/test_http_engine_and_tcp.py::test_sensitive_methods_blocked_on_external_hosts_by_default PASSED [ 82%]
tests/test_scenarios_and_diagrams.py::test_all_17_pedagogical_scenarios_succeed_offline PASSED [ 88%]
tests/test_scenarios_and_diagrams.py::test_sequence_diagram_builder_svg_and_png_exports PASSED [ 94%]
tests/test_ui_main_window.py::test_main_window_startup_navigation_themes_and_layout PASSED [100%]

17 passed in 17.47s
```
