"""Les 17+ scénarios pédagogiques automatisés en 1 clic (fonctionnant 100 % hors-ligne sur le serveur local)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from weblab.config import (
    DEMO_PROXY_AUTH_PASS,
    DEMO_PROXY_AUTH_USER,
    DEMO_SERVER_AUTH_PASS,
    DEMO_SERVER_AUTH_USER,
)
from weblab.core.dns_resolver import DnsResolver
from weblab.core.http_engine import HttpEngine
from weblab.demo_server.demo_http_server import DemoHttpServer
from weblab.models.network_models import ExchangeTrace, SequenceEvent
from weblab.proxy.forward_proxy import ForwardProxyServer


@dataclass
class ScenarioDefinition:
    scenario_id: str
    title: str
    category: str
    button_label: str
    course_reference: str
    description: str


@dataclass
class ScenarioRunResult:
    scenario: ScenarioDefinition
    primary_trace: ExchangeTrace
    summary_markdown: str
    extra_data: dict[str, Any]


SCENARIOS_CATALOG: list[ScenarioDefinition] = [
    ScenarioDefinition(
        "get_social",
        "Tester GET (Exercice social.html complet)",
        "Méthodes HTTP",
        "Tester GET",
        "Exercice.pdf & CorrectionExerciceRS.pdf (Q1)",
        "Charge social.html ainsi que style.css, logo.png et rs.jpg sur une connexion HTTP/1.1 Keep-Alive unique.",
    ),
    ScenarioDefinition(
        "head_info",
        "Tester HEAD (Métadonnées sans corps)",
        "Méthodes HTTP",
        "Tester HEAD",
        "Chapitre II — Méthode HEAD (p. 57 & 146)",
        "Récupère uniquement les en-têtes (Content-Length, Last-Modified, ETag, Server) de social.html sans transférer le corps.",
    ),
    ScenarioDefinition(
        "post_form",
        "Tester POST (Formulaire & Réponse Chunked)",
        "Méthodes HTTP",
        "Tester POST",
        "Chapitre II — POST & Transfer-Encoding: chunked (p. 187-204)",
        "Envoie des données de formulaire vers /choix.php et décode une réponse 201 Created encodée par blocs (chunked).",
    ),
    ScenarioDefinition(
        "put_upload",
        "Tester PUT (Dépôt d'une ressource locale)",
        "Méthodes HTTP",
        "Tester PUT",
        "Chapitre II — Méthode PUT (p. 158 & 284)",
        "Crée ou met à jour la ressource /api/files/twitter.jpg sur le serveur local de démonstration.",
    ),
    ScenarioDefinition(
        "delete_file",
        "Tester DELETE (Suppression d'une ressource locale)",
        "Méthodes HTTP",
        "Tester DELETE",
        "Chapitre II — Méthode DELETE (p. 159 & 284)",
        "Crée puis supprime proprement la ressource /api/files/twitter.jpg sur le serveur local.",
    ),
    ScenarioDefinition(
        "redirect_301",
        "Tester une redirection 301 (Permanente)",
        "Redirections & Erreurs",
        "Tester une redirection 301",
        "CorrectionExerciceRS.pdf (Q3) — 301 Moved Permanently",
        "Demande une URL déplacée définitivement, observe Location et suit automatiquement la redirection vers /exercices/social.html.",
    ),
    ScenarioDefinition(
        "redirect_302",
        "Tester une redirection 302 (Temporaire)",
        "Redirections & Erreurs",
        "Tester une redirection 302",
        "CorrectionExerciceRS.pdf (Q2) — 302 Found",
        "Demande une URL déplacée temporairement, observe l'en-tête Location et suit la redirection vers /exercices/social.html.",
    ),
    ScenarioDefinition(
        "error_404",
        "Tester une erreur 404 (Non trouvé)",
        "Redirections & Erreurs",
        "Tester une erreur 404",
        "Chapitre I (p. 21) & Chapitre II (p. 206) — 404 Not Found",
        "Demande une ressource inexistante /exercice/introuvable.html et observe la réponse 404 personnalisée.",
    ),
    ScenarioDefinition(
        "cache_miss",
        "Tester Cache MISS (Premier chargement)",
        "Cache HTTP",
        "Tester Cache MISS",
        "Chapitre II — Serveur Cache & En-têtes Cache-Control (p. 100-108)",
        "Purge la ressource du cache puis effectue un GET : observe le Cache MISS, la réponse 200 OK et la mise en cache.",
    ),
    ScenarioDefinition(
        "cache_hit",
        "Tester Cache HIT (Ressource fraîche)",
        "Cache HTTP",
        "Tester Cache HIT",
        "Chapitre II — Cache local valide (p. 100)",
        "Garantit la présence fraîche en cache puis redemande la ressource : 0 octet réseau transféré et 0 connexion TCP ouverte !",
    ),
    ScenarioDefinition(
        "cache_304",
        "Tester 304 Not Modified (Revalidation)",
        "Cache HTTP",
        "Tester 304",
        "Chapitre II — GET conditionnel If-Modified-Since / ETag (p. 81-84 & 105-107)",
        "Expire l'entrée en cache puis relance GET : le moteur envoie If-Modified-Since & If-None-Match et reçoit 304 Not Modified sans corps.",
    ),
    ScenarioDefinition(
        "cache_modified_200",
        "Tester une ressource modifiée (200 OK après revalidation)",
        "Cache HTTP",
        "Tester une ressource modifiée",
        "Chapitre II — Cas N°3 : ressource modifiée depuis la date en cache (p. 85-87)",
        "Modifie réellement social.html sur le serveur local, expire le cache et relance GET : le serveur détecte le changement et renvoie 200 OK avec le nouveau contenu.",
    ),
    ScenarioDefinition(
        "auth_401",
        "Tester une authentification 401 (Serveur Web)",
        "Authentification & Proxy",
        "Tester une authentification 401",
        "Chapitre II — Exercice Authentification Basic realm=\"isims\" (p. 121-128)",
        "1ère requête sans Authorization -> 401 + WWW-Authenticate, suivie automatiquement de la requête avec Authorization: Basic mohamed:hkm4c -> 200 OK.",
    ),
    ScenarioDefinition(
        "proxy_407",
        "Tester une authentification proxy 407 (Forward Proxy)",
        "Authentification & Proxy",
        "Tester une authentification proxy 407",
        "Chapitre II — Serveur Proxy & Proxy-Authenticate (p. 111-118 & 207-209)",
        "Traverse le Forward Proxy local : 1er essai -> 407 Proxy-Authenticate, 2e essai avec Proxy-Authorization (retiré par le Proxy avant le Serveur Web, ajout de Via) -> 200 OK.",
    ),
    ScenarioDefinition(
        "compare_http10_11",
        "Comparer HTTP/1.0 et HTTP/1.1 (Connexions TCP)",
        "Transport TCP & DNS",
        "Comparer HTTP/1.0 et HTTP/1.1",
        "Chapitre II — Connexions persistantes HTTP/1.0 vs HTTP/1.1 (p. 91-99)",
        "Charge les 4 fichiers de social.html en HTTP/1.0 (4 connexions TCP distinctes) puis en HTTP/1.1 Keep-Alive (1 seule connexion TCP réutilisée).",
    ),
    ScenarioDefinition(
        "cookies_flow",
        "Tester les cookies (Set-Cookie & Cookie)",
        "Cookies & Session",
        "Tester les cookies",
        "Chapitre II — Gestion d'état et Cookies (p. 163-176)",
        "Exécute POST /cookies/login (réception de Set-Cookie SESSID HttpOnly) puis GET /cookies/profile qui renvoie automatiquement l'en-tête Cookie.",
    ),
    ScenarioDefinition(
        "dns_lookup",
        "Tester DNS (Résolution réelle IPv4 / IPv6 / PTR)",
        "Transport TCP & DNS",
        "Tester DNS",
        "Chapitre II — DNS, FQDN, TLD et Resource Records (p. 212-249)",
        "Effectue une résolution DNS réelle, chronomètre le temps en millisecondes et affiche les adresses IPv4 (A), IPv6 (AAAA) et le nom inverse (PTR).",
    ),
]


class ScenarioRunner:
    """Exécuteur orchestrant les 17 scénarios pédagogiques sur les véritables composants réseau."""

    def __init__(
        self,
        engine: HttpEngine,
        demo_server: DemoHttpServer,
        proxy_server: ForwardProxyServer,
        dns_resolver: DnsResolver,
    ) -> None:
        self.engine = engine
        self.demo = demo_server
        self.proxy = proxy_server
        self.dns = dns_resolver

    def run(self, scenario_id: str) -> ScenarioRunResult:
        if not self.demo.is_running:
            self.demo.start()
        spec = next((s for s in SCENARIOS_CATALOG if s.scenario_id == scenario_id), SCENARIOS_CATALOG[0])
        base = self.demo.base_url

        if scenario_id == "get_social":
            self.demo.reset_course_state()
            self.engine.cache.clear_all()
            self.engine.tcp_pool.close_all_idle()
            trace = self.engine.execute(
                "GET",
                f"{base}/exercice/social.html",
                http_version="HTTP/1.1",
                use_cache=True,
                use_proxy=False,
                fetch_subresources=True,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Exercice Q1 : GET social.html + 3 sous-ressources (HTTP/1.1 Keep-Alive)",
            )
            total_res = 1 + len(trace.sub_exchanges)
            summary = (
                f"### Résultat : Chargement complet de `social.html` ({total_res} ressources)\n"
                f"- **Statut principal :** `{trace.response.status_code} {trace.response.reason_phrase}`\n"
                f"- **Sous-ressources chargées :** `style.css`, `logo.png`, `rs.jpg`\n"
                f"- **Connexions TCP établies :** `{trace.tcp_connections_opened}` | "
                f"**Réutilisations Keep-Alive :** `{trace.tcp_connections_reused}`\n"
                f"- **Conformité au cours :** Une seule connexion TCP est ouverte au début (`Établissement TCP`), "
                f"réutilisée pour les 4 requêtes HTTP/1.1, puis libérée à la fin (`Libération TCP`)."
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id == "head_info":
            self.demo.reset_course_state()
            trace = self.engine.execute(
                "HEAD",
                f"{base}/exercice/social.html",
                http_version="HTTP/1.1",
                use_cache=False,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Scénario HEAD /exercice/social.html (En-têtes sans corps)",
            )
            cl = trace.response.headers.get("Content-Length", "?")
            summary = (
                f"### Résultat : Méthode `HEAD`\n"
                f"- **Statut :** `{trace.response.status_code} {trace.response.reason_phrase}`\n"
                f"- **En-tête `Content-Length` annoncé :** `{cl} octets`\n"
                f"- **Taille réelle du corps transféré :** `{len(trace.response.body)} octet` (aucun corps transmis !)\n"
                f"- **En-tête `Last-Modified` :** `{trace.response.headers.get('Last-Modified', '-')}`"
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id == "post_form":
            payload = "valeur1=Apache+2.4&valeur2=Etudiants+ISIMS&submit=Envoyer"
            trace = self.engine.execute(
                "POST",
                f"{base}/choix.php",
                http_version="HTTP/1.1",
                headers={"Referer": f"{base}/exercice/social.html"},
                body=payload,
                use_cache=False,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Scénario POST /choix.php (201 Created + Chunked)",
            )
            summary = (
                f"### Résultat : Méthode `POST` & Encodage `chunked`\n"
                f"- **Statut :** `{trace.response.status_code} {trace.response.reason_phrase}`\n"
                f"- **Corps envoyé :** `{payload}` (`{len(payload)} octets`)\n"
                f"- **Transfer-Encoding :** `{'chunked' if trace.response.is_chunked else 'standard'}`\n"
                f"- **Données décodées :** `{len(trace.response.body)} octets` réassemblés depuis les blocs hexadécimaux."
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id == "put_upload":
            content = b"Contenu image binaire simule pour twitter.jpg depose via PUT dans WebLab Browser."
            trace = self.engine.execute(
                "PUT",
                f"{base}/api/files/twitter.jpg",
                http_version="HTTP/1.1",
                headers={"Content-Type": "application/octet-stream"},
                body=content,
                use_cache=False,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Scénario PUT /api/files/twitter.jpg",
            )
            summary = (
                f"### Résultat : Méthode `PUT`\n"
                f"- **Statut :** `{trace.response.status_code} {trace.response.reason_phrase}`\n"
                f"- **Ressource créée/mise à jour :** `{base}/api/files/twitter.jpg` (`{len(content)} octets`)\n"
                f"- **Sécurité :** Autorisée car l'hôte cible est strictement local (`127.0.0.1`)."
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id == "delete_file":
            # S'assurer d'abord que la ressource existe pour démontrer une vraie suppression réussie
            self.engine.execute(
                "PUT",
                f"{base}/api/files/twitter.jpg",
                body=b"Fichier temporaire avant suppression DELETE",
                use_cache=False,
                use_proxy=False,
                source_module="Scénario Démo",
                title="Préparation PUT avant DELETE",
            )
            trace = self.engine.execute(
                "DELETE",
                f"{base}/api/files/twitter.jpg",
                http_version="HTTP/1.1",
                use_cache=False,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Scénario DELETE /api/files/twitter.jpg",
            )
            summary = (
                f"### Résultat : Méthode `DELETE`\n"
                f"- **Statut :** `{trace.response.status_code} {trace.response.reason_phrase}`\n"
                f"- **Réponse serveur :** `{trace.response.text_preview}`\n"
                f"- Une nouvelle requête GET sur `/api/files/twitter.jpg` renverra désormais `404 Not Found`."
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id in ("redirect_301", "redirect_302"):
            code = 301 if scenario_id == "redirect_301" else 302
            self.demo.reset_course_state()
            self.engine.tcp_pool.close_all_idle()
            trace = self.engine.execute(
                "GET",
                f"{base}/redirect/{code}",
                http_version="HTTP/1.1",
                use_cache=False,
                use_proxy=False,
                follow_redirects=True,
                close_connection_after=True,
                source_module="Scénario Démo",
                title=f"Scénario Redirection {code} suivie automatiquement",
            )
            summary = (
                f"### Résultat : Redirection HTTP `{code}` suivie automatiquement\n"
                f"- **1er échange :** `GET /redirect/{code}` → `{code}` avec en-tête `Location: {base}/exercices/social.html`\n"
                f"- **2e échange automatique :** `GET /exercices/social.html` → `{trace.response.status_code} {trace.response.reason_phrase}`\n"
                f"- **Diagramme de séquence :** Les deux allers-retours sur la même connexion TCP sont visibles."
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id == "error_404":
            trace = self.engine.execute(
                "GET",
                f"{base}/exercice/introuvable.html",
                http_version="HTTP/1.1",
                use_cache=False,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Scénario Erreur 404 Not Found",
            )
            summary = (
                f"### Résultat : Erreur `404 Not Found`\n"
                f"- **Statut reçu :** `{trace.response.status_code} {trace.response.reason_phrase}`\n"
                f"- **Page d'erreur personnalisée :** reçue (`{len(trace.response.body)} octets`), guidant l'utilisateur vers l'accueil."
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id == "cache_miss":
            self.demo.reset_course_state()
            target_url = f"{base}/exercice/social.html"
            self.engine.cache.delete_entry(self.engine.cache.make_key("GET", target_url))
            self.engine.cache.enabled = True
            trace = self.engine.execute(
                "GET",
                target_url,
                http_version="HTTP/1.1",
                use_cache=True,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Scénario Cache MISS (Chargement réseau + Stockage)",
            )
            summary = (
                f"### Résultat : `Cache MISS`\n"
                f"- **Décision du Cache :** `{trace.response.cache_status}` (ressource absente du cache local)\n"
                f"- **Réponse Serveur :** `{trace.response.status_code} {trace.response.reason_phrase}` (`{len(trace.response.body)} octets`)\n"
                f"- **Stocké avec :** `ETag={trace.response.headers.get('ETag')}` et `Last-Modified={trace.response.headers.get('Last-Modified')}`."
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id == "cache_hit":
            self.demo.reset_course_state()
            target_url = f"{base}/exercice/social.html"
            self.engine.cache.enabled = True
            # S'assurer que l'entrée est présente et fraîche
            key = self.engine.cache.make_key("GET", target_url)
            existing = self.engine.cache.get_entry(key)
            if existing is None or not existing.is_fresh():
                self.engine.execute(
                    "GET",
                    target_url,
                    use_cache=True,
                    use_proxy=False,
                    source_module="Scénario Démo",
                    title="Pré-remplissage du cache avant Cache HIT",
                )
            trace = self.engine.execute(
                "GET",
                target_url,
                http_version="HTTP/1.1",
                use_cache=True,
                use_proxy=False,
                source_module="Scénario Démo",
                title="Scénario Cache HIT (0 octet réseau, 0 connexion TCP)",
            )
            summary = (
                f"### Résultat : `Cache HIT`\n"
                f"- **Décision du Cache :** `{trace.response.cache_status}`\n"
                f"- **Données économisées :** `{trace.response.bytes_saved} octets`\n"
                f"- **Connexions TCP ouvertes :** `{trace.tcp_connections_opened}` (aucun paquet envoyé sur le réseau !)"
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id == "cache_304":
            self.demo.reset_course_state()
            target_url = f"{base}/exercice/social.html"
            self.engine.cache.enabled = True
            key = self.engine.cache.make_key("GET", target_url)
            self.engine.cache.delete_entry(key)
            self.engine.execute(
                "GET",
                target_url,
                use_cache=True,
                use_proxy=False,
                source_module="Scénario Démo",
                title="Mise en cache initiale avant test 304",
            )
            # Expirer manuellement l'entrée pour forcer la revalidation conditionnelle !
            self.engine.cache.expire_entry_manually(key)
            self.engine.tcp_pool.close_all_idle()
            trace = self.engine.execute(
                "GET",
                target_url,
                http_version="HTTP/1.1",
                use_cache=True,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Scénario Revalidation Cache -> 304 Not Modified",
            )
            summary = (
                f"### Résultat : Revalidation `304 Not Modified`\n"
                f"- **En-têtes conditionnels envoyés :** `If-Modified-Since: {trace.request.headers.get('If-Modified-Since')}` "
                f"et `If-None-Match: {trace.request.headers.get('If-None-Match')}`\n"
                f"- **Code reçu sur le réseau :** `{trace.response.status_code} {trace.response.reason_phrase}` (corps réseau = 0 octet)\n"
                f"- **Statut Cache :** `{trace.response.cache_status}` — `{trace.response.bytes_saved} octets` économisés !"
            )
            return ScenarioRunResult(spec, trace, summary, {})

        if scenario_id == "cache_modified_200":
            self.demo.reset_course_state()
            target_url = f"{base}/exercice/social.html"
            self.engine.cache.enabled = True
            key = self.engine.cache.make_key("GET", target_url)
            self.engine.cache.delete_entry(key)
            self.engine.execute(
                "GET",
                target_url,
                use_cache=True,
                use_proxy=False,
                source_module="Scénario Démo",
                title="Mise en cache version V1 avant modification serveur",
            )
            mutation = self.demo.mutate_social_resource("Catalogue mis à jour sur le serveur !")
            self.engine.cache.expire_entry_manually(key)
            self.engine.tcp_pool.close_all_idle()
            trace = self.engine.execute(
                "GET",
                target_url,
                http_version="HTTP/1.1",
                use_cache=True,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Scénario Ressource Modifiée -> 200 OK (Nouvel ETag)",
            )
            summary = (
                f"### Résultat : Ressource modifiée sur le serveur (`200 OK`)\n"
                f"- **Requête conditionnelle envoyée** avec l'ancien `ETag` et `If-Modified-Since`.\n"
                f"- **Détection serveur :** La ressource a changé (`ETag={mutation['etag']}`).\n"
                f"- **Réponse :** `{trace.response.status_code} {trace.response.reason_phrase}` avec le nouveau corps (`{len(trace.response.body)} octets`) qui remplace l'ancienne version en cache."
            )
            return ScenarioRunResult(spec, trace, summary, mutation)

        if scenario_id == "auth_401":
            self.engine.tcp_pool.close_all_idle()
            target_url = f"{base}/prive/secret.html"
            # Étape 1 : Sans identifiants -> 401
            t1 = self.engine.execute(
                "GET",
                target_url,
                http_version="HTTP/1.1",
                use_cache=False,
                use_proxy=False,
                close_connection_after=False,
                source_module="Scénario Démo",
                title="Étape 1/2 : GET /prive/secret.html sans Authorization (401)",
            )
            # Étape 2 : Avec Authorization Basic mohamed:hkm4c -> 200 OK
            auth_val = self.engine.encode_basic_auth(DEMO_SERVER_AUTH_USER, DEMO_SERVER_AUTH_PASS)
            t2 = self.engine.execute(
                "GET",
                target_url,
                http_version="HTTP/1.1",
                headers={"Authorization": auth_val},
                use_cache=False,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Authentification Serveur 401 -> Authorization Basic -> 200 OK",
            )
            # Combiner les événements réels des 2 étapes sur un seul diagramme pédagogique complet !
            combined_events = list(t1.events) + list(t2.events)
            t2.events = combined_events
            summary = (
                f"### Résultat : Défi `401 Unauthorized` puis succès `200 OK`\n"
                f"- **1er essai (sans identifiants) :** `401 Unauthorized` + `WWW-Authenticate: {t1.response.headers.get('WWW-Authenticate')}`\n"
                f"- **2e essai (`{DEMO_SERVER_AUTH_USER}:{DEMO_SERVER_AUTH_PASS}`) :** En-tête `Authorization: {auth_val}` → `{t2.response.status_code} {t2.response.reason_phrase}`."
            )
            return ScenarioRunResult(spec, t2, summary, {"step1_status": t1.response.status_code})

        if scenario_id == "proxy_407":
            was_running = self.proxy.is_running
            prev_auth = self.proxy.require_auth
            if not was_running:
                self.proxy.start()
            self.proxy.require_auth = True
            self.proxy.shared_cache.clear_all()

            prev_engine_cfg = (
                self.engine.proxy_enabled,
                self.engine.proxy_host,
                self.engine.proxy_port,
                self.engine.proxy_auth_user,
                self.engine.proxy_auth_pass,
            )
            try:
                self.engine.tcp_pool.close_all_idle()
                target_url = f"{base}/exercice/social.html"
                # Étape 1 : Traversée du proxy SANS Proxy-Authorization -> 407 !
                self.engine.configure_proxy(True, "127.0.0.1", self.proxy.port, "", "")
                t1 = self.engine.execute(
                    "GET",
                    target_url,
                    http_version="HTTP/1.1",
                    use_cache=False,
                    use_proxy=True,
                    source_module="Scénario Démo",
                    title="Étape 1/2 : Requête via Proxy sans Proxy-Authorization (407)",
                )
                # Étape 2 : Traversée du proxy AVEC Proxy-Authorization -> 200 OK !
                self.engine.configure_proxy(
                    True,
                    "127.0.0.1",
                    self.proxy.port,
                    DEMO_PROXY_AUTH_USER,
                    DEMO_PROXY_AUTH_PASS,
                )
                t2 = self.engine.execute(
                    "GET",
                    target_url,
                    http_version="HTTP/1.1",
                    use_cache=False,
                    use_proxy=True,
                    close_connection_after=True,
                    source_module="Scénario Démo",
                    title="Authentification Proxy 407 -> Proxy-Authorization -> Relais Serveur 200 OK",
                )
                t2.events = list(t1.events) + list(t2.events)
            finally:
                self.proxy.require_auth = prev_auth
                self.engine.configure_proxy(*prev_engine_cfg)

            p_auth_hdr = self.engine.encode_basic_auth(DEMO_PROXY_AUTH_USER, DEMO_PROXY_AUTH_PASS)
            summary = (
                f"### Résultat : Authentification Proxy `407` vs Serveur\n"
                f"- **1er essai :** Le Forward Proxy bloque avec `407 Proxy Authentication Required` et `Proxy-Authenticate: {t1.response.headers.get('Proxy-Authenticate')}` (le Serveur Web n'est même pas contacté).\n"
                f"- **2e essai :** Le client envoie `Proxy-Authorization: {p_auth_hdr}`.\n"
                f"- **Relais conforme au cours :** Le Proxy valide l'identité, **supprime `Proxy-Authorization`**, ajoute `Via: {t2.response.headers.get('Via')}` et relaie la requête au Serveur Web qui répond `200 OK`."
            )
            return ScenarioRunResult(spec, t2, summary, {"step1_status": t1.response.status_code})

        if scenario_id == "compare_http10_11":
            self.demo.reset_course_state()
            self.engine.tcp_pool.close_all_idle()
            t_10 = self.engine.execute(
                "GET",
                f"{base}/exercice/social.html",
                http_version="HTTP/1.0",
                use_cache=False,
                use_proxy=False,
                fetch_subresources=True,
                source_module="Scénario Démo",
                title="Comparaison 1/2 : Chargement complet en HTTP/1.0 (4 connexions TCP)",
            )
            self.engine.tcp_pool.close_all_idle()
            t_11 = self.engine.execute(
                "GET",
                f"{base}/exercice/social.html",
                http_version="HTTP/1.1",
                use_cache=False,
                use_proxy=False,
                fetch_subresources=True,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Comparaison HTTP/1.0 (4 TCP) vs HTTP/1.1 Keep-Alive (1 TCP)",
            )
            combined = ExchangeTrace(
                title="Comparaison HTTP/1.0 (non-persistant) vs HTTP/1.1 (Keep-Alive)",
                source_module="Scénario Démo",
                request=t_11.request,
                response=t_11.response,
                events=[
                    SequenceEvent(
                        source="Client",
                        target="Serveur Web",
                        event_type="note",
                        label="--- PHASE A : HTTP/1.0 (1 connexion TCP par ressource) ---",
                    ),
                    *t_10.events,
                    SequenceEvent(
                        source="Client",
                        target="Serveur Web",
                        event_type="note",
                        label="--- PHASE B : HTTP/1.1 Keep-Alive (1 seule connexion TCP réutilisée) ---",
                    ),
                    *t_11.events,
                ],
                tcp_connections_opened=t_10.tcp_connections_opened + t_11.tcp_connections_opened,
                tcp_connections_reused=t_11.tcp_connections_reused,
                total_elapsed_ms=round(t_10.total_elapsed_ms + t_11.total_elapsed_ms, 2),
            )
            self.engine._record_trace(combined)
            summary = (
                f"### Résultat : Comparaison réelle `HTTP/1.0` vs `HTTP/1.1`\n"
                f"| Critère observé | HTTP/1.0 (`Connection: close`) | HTTP/1.1 (`Connection: Keep-Alive`) |\n"
                f"|---|---|---|\n"
                f"| Ressources chargées | 4 (`social.html`, `style.css`, `logo.png`, `rs.jpg`) | 4 (`social.html`, `style.css`, `logo.png`, `rs.jpg`) |\n"
                f"| **Connexions TCP établies** | **`{t_10.tcp_connections_opened}`** | **`{t_11.tcp_connections_opened}`** |\n"
                f"| **Connexions TCP réutilisées** | **`{t_10.tcp_connections_reused}`** | **`{t_11.tcp_connections_reused}`** |\n"
                f"| Temps total mesuré | `{t_10.total_elapsed_ms:.2f} ms` | `{t_11.total_elapsed_ms:.2f} ms` |"
            )
            return ScenarioRunResult(
                spec,
                combined,
                summary,
                {"http10_tcp": t_10.tcp_connections_opened, "http11_tcp": t_11.tcp_connections_opened},
            )

        if scenario_id == "cookies_flow":
            self.engine.cookies.clear_all()
            self.engine.tcp_pool.close_all_idle()
            t1 = self.engine.execute(
                "POST",
                f"{base}/cookies/login",
                http_version="HTTP/1.1",
                body="username=mohamed",
                use_cache=False,
                use_cookies=True,
                use_proxy=False,
                source_module="Scénario Démo",
                title="Étape 1/2 : POST /cookies/login (Réception Set-Cookie)",
            )
            t2 = self.engine.execute(
                "GET",
                f"{base}/cookies/profile",
                http_version="HTTP/1.1",
                use_cache=False,
                use_cookies=True,
                use_proxy=False,
                close_connection_after=True,
                source_module="Scénario Démo",
                title="Cycle Cookies : Set-Cookie (201) -> Envoi automatique Cookie (200)",
            )
            t2.events = list(t1.events) + list(t2.events)
            sent_cookie = t2.request.headers.get("Cookie", "")
            summary = (
                f"### Résultat : Gestion de Session par Cookies\n"
                f"- **Étape 1 (`POST /cookies/login`) :** `201 Created` avec `{len(t1.response.set_cookies)}` en-têtes `Set-Cookie` (`SESSID=hkm4c; HttpOnly`, `visites=1`, `utilisateur=mohamed`).\n"
                f"- **Étape 2 (`GET /cookies/profile`) :** Le navigateur joint automatiquement `Cookie: {sent_cookie}` → Le serveur incrémente la visite !"
            )
            return ScenarioRunResult(spec, t2, summary, {"sent_cookie": sent_cookie})

        # Scénario 17 : DNS
        res_local = self.dns.resolve("localhost")
        trace = ExchangeTrace(
            title=f"Résolution DNS réelle : {res_local.hostname} ({res_local.fqdn})",
            source_module="Scénario Démo",
            events=[
                SequenceEvent(
                    source="Client",
                    target="Serveur Web",
                    event_type="note",
                    label=f"Requête DNS A / AAAA pour {res_local.fqdn}",
                    sublabel=f"TLD={res_local.tld} | Résolu en {res_local.elapsed_ms:.2f} ms",
                ),
                SequenceEvent(
                    source="Serveur Web",
                    target="Client",
                    event_type="note",
                    label=f"IPv4: {', '.join(res_local.ipv4_addresses) or 'Aucune'} | IPv6: {', '.join(res_local.ipv6_addresses) or 'Aucune'}",
                    sublabel=f"PTR inverse : {res_local.reverse_ptr}",
                ),
            ],
            total_elapsed_ms=res_local.elapsed_ms,
        )
        self.engine._record_trace(trace)
        summary = (
            f"### Résultat : Résolution DNS réelle (`{res_local.hostname}`)\n"
            f"- **FQDN :** `{res_local.fqdn}` | **TLD :** `{res_local.tld}`\n"
            f"- **Enregistrements IPv4 (`A`) :** `{', '.join(res_local.ipv4_addresses) or 'Aucun'}`\n"
            f"- **Enregistrements IPv6 (`AAAA`) :** `{', '.join(res_local.ipv6_addresses) or 'Aucun'}`\n"
            f"- **Pointeur inverse (`PTR`) :** `{res_local.reverse_ptr}`\n"
            f"- **Temps de résolution mesuré :** `{res_local.elapsed_ms:.2f} ms`"
        )
        return ScenarioRunResult(spec, trace, summary, {"dns": res_local})
