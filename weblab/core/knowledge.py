"""Base de connaissances pédagogiques en français alignée sur le cours de M. Mohamed Hadj Kacem."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HeaderExplanation:
    name: str
    direction: str  # "Requête", "Réponse", "Requête & Réponse"
    category: str
    summary: str
    course_detail: str
    example: str


@dataclass(frozen=True)
class StatusExplanation:
    code: int
    phrase_en: str
    phrase_fr: str
    family: str
    explanation: str
    course_use_case: str


HTTP_HEADERS_KNOWLEDGE: dict[str, HeaderExplanation] = {
    h.name.lower(): h
    for h in [
        HeaderExplanation(
            "Host",
            "Requête",
            "Identification",
            "Nom de domaine (et port éventuel) du serveur Web ciblé.",
            "Obligatoire en HTTP/1.1 : permet à un même serveur physique d'héberger plusieurs sites Web virtuels (VirtualHost Apache/IIS) sur la même adresse IP.",
            "Host: www.isims.com",
        ),
        HeaderExplanation(
            "User-Agent",
            "Requête",
            "Identification",
            "Identifie le logiciel client (navigateur, version, système d'exploitation).",
            "Utilisé dans les journaux (logs) du serveur Web pour connaître la répartition des navigateurs et systèmes d'exploitation des visiteurs.",
            "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) WebLabBrowser/1.0",
        ),
        HeaderExplanation(
            "Accept",
            "Requête",
            "Négociation de contenu",
            "Types MIME acceptés par le client (avec facteurs de qualité q optionnels).",
            "Indique quels formats de documents le navigateur sait afficher : HTML, images PNG/JPEG, JSON, etc. Si le serveur ne peut pas satisfaire Accept, il renvoie 406.",
            "Accept: text/html, image/jpeg, image/png, */*;q=0.8",
        ),
        HeaderExplanation(
            "Accept-Language",
            "Requête",
            "Négociation de contenu",
            "Langues naturelles préférées par l'utilisateur.",
            "Permet au serveur d'envoyer la version linguistique adaptée de la ressource (ex. français en priorité, puis anglais).",
            "Accept-Language: fr, en;q=0.7",
        ),
        HeaderExplanation(
            "Accept-Encoding",
            "Requête",
            "Négociation de contenu",
            "Algorithmes de compression supportés par le client.",
            "Permet de compresser le corps HTTP (gzip, deflate, identity) afin de réduire le volume transféré sur le réseau.",
            "Accept-Encoding: gzip, deflate, identity",
        ),
        HeaderExplanation(
            "Connection",
            "Requête & Réponse",
            "Transport TCP",
            "Contrôle le maintien ou la fermeture de la connexion TCP sous-jacente.",
            "En HTTP/1.0, la connexion est fermée par défaut (close). En HTTP/1.1, Connection: Keep-Alive maintient la connexion TCP ouverte pour enchaîner plusieurs requêtes (HTML, CSS, images) sans refaire le handshake TCP.",
            "Connection: Keep-Alive",
        ),
        HeaderExplanation(
            "Content-Type",
            "Requête & Réponse",
            "Corps du message",
            "Type MIME et jeu de caractères du corps transmis.",
            "Indique au destinataire comment interpréter les octets reçus (page text/html, feuille text/css, image/png, formulaire application/x-www-form-urlencoded).",
            "Content-Type: text/html; charset=UTF-8",
        ),
        HeaderExplanation(
            "Content-Length",
            "Requête & Réponse",
            "Corps du message",
            "Taille exacte du corps du message en octets.",
            "Indispensable pour maintenir une connexion persistante (Keep-Alive) sans encodage chunked, afin que le client sache exactement où finit la réponse.",
            "Content-Length: 1245",
        ),
        HeaderExplanation(
            "Date",
            "Réponse",
            "Métadonnées Serveur",
            "Date et heure GMT de génération de la réponse par le serveur.",
            "Sert de référence temporelle officielle pour calculer l'âge d'une ressource mise en cache.",
            "Date: Fri, 03 Oct 2015 10:40:26 GMT",
        ),
        HeaderExplanation(
            "Server",
            "Réponse",
            "Métadonnées Serveur",
            "Nom et version du logiciel serveur Web (et modules installés).",
            "Exemple typique du cours : Apache/2.4, Apache/3.2 ou Microsoft-IIS/7.5.",
            "Server: WebLab-DemoServer/1.0 (Apache-Sim/2.4)",
        ),
        HeaderExplanation(
            "Location",
            "Réponse",
            "Redirection",
            "Nouvelle URL cible lors d'une redirection (3xx) ou création de ressource (201).",
            "Accompagne les réponses 301 (déplacé définitivement) et 302 (déplacé temporairement). Le navigateur émet automatiquement une nouvelle requête GET vers cette adresse.",
            "Location: http://127.0.0.1:18080/exercices/social.html",
        ),
        HeaderExplanation(
            "Authorization",
            "Requête",
            "Authentification Serveur",
            "Preuve d'identité envoyée par le client au serveur Web final.",
            "Envoyé après réception d'une erreur 401. En mode Basic, contient 'Basic ' suivi de Base64(utilisateur:mot_de_passe).",
            "Authorization: Basic bW9oYW1lZDpoa200Yw==",
        ),
        HeaderExplanation(
            "Proxy-Authorization",
            "Requête",
            "Authentification Proxy",
            "Preuve d'identité envoyée par le client spécifiquement au serveur Proxy.",
            "Envoyé après réception d'un code 407. Règle fondamentale du cours : cet en-tête est consommé par le Proxy et NE DOIT JAMAIS être retransmis au serveur Web final.",
            "Proxy-Authorization: Basic aXNpbXMyMDI2OndlYmxhYg==",
        ),
        HeaderExplanation(
            "WWW-Authenticate",
            "Réponse",
            "Authentification Serveur",
            "Défi d'authentification émis par le serveur Web lors d'un code 401.",
            "Précise la méthode (Basic ou Digest) et l'espace protégé (realm, ex. realm=\"isims\").",
            'WWW-Authenticate: Basic realm="isims"',
        ),
        HeaderExplanation(
            "Proxy-Authenticate",
            "Réponse",
            "Authentification Proxy",
            "Défi d'authentification émis par le serveur Proxy lors d'un code 407.",
            "Indique au navigateur qu'il doit s'identifier auprès de l'intermédiaire proxy (ex. Basic realm=\"private\") avant tout relais.",
            'Proxy-Authenticate: Basic realm="private"',
        ),
        HeaderExplanation(
            "Cookie",
            "Requête",
            "Gestion de Session",
            "Renvoie au serveur les cookies précédemment enregistrés pour ce domaine et chemin.",
            "Pallie l'absence d'état (stateless) du protocole HTTP en transmettant l'identifiant de session (SESSID) ou les préférences utilisateur.",
            "Cookie: SESSID=hkm4c; visites=3; nom=TOUNSI",
        ),
        HeaderExplanation(
            "Set-Cookie",
            "Réponse",
            "Gestion de Session",
            "Ordonne au navigateur d'enregistrer un cookie côté client.",
            "Comprend nom=valeur et des attributs optionnels : Expires, Max-Age, Domain, Path, Secure (HTTPS uniquement) et HttpOnly (inaccessible au JavaScript).",
            "Set-Cookie: SESSID=hkm4c; Path=/; Max-Age=3600; HttpOnly",
        ),
        HeaderExplanation(
            "Cache-Control",
            "Requête & Réponse",
            "Cache HTTP",
            "Directives modernes HTTP/1.1 pilotant la mise en cache.",
            "Directives clés du cours : max-age=N (durée de fraîcheur en secondes), public, private, no-cache (revalidation obligatoire auprès du serveur), no-store (interdiction totale de stocker).",
            "Cache-Control: public, max-age=432000",
        ),
        HeaderExplanation(
            "Expires",
            "Réponse",
            "Cache HTTP",
            "Date et heure GMT exactes après lesquelles la ressource en cache est considérée expirée.",
            "Mécanisme historique introduit dès HTTP/1.0. Si Cache-Control: max-age est présent en HTTP/1.1, max-age est prioritaire.",
            "Expires: Wed, 07 Oct 2015 11:49:26 GMT",
        ),
        HeaderExplanation(
            "Last-Modified",
            "Réponse",
            "Cache HTTP",
            "Date et heure GMT de dernière modification du fichier sur le serveur.",
            "Conservée par le cache pour effectuer ultérieurement un GET conditionnel avec If-Modified-Since.",
            "Last-Modified: Thu, 02 Oct 2015 11:49:26 GMT",
        ),
        HeaderExplanation(
            "If-Modified-Since",
            "Requête",
            "Cache HTTP",
            "Rend la requête GET conditionnelle à une modification postérieure à cette date.",
            "Si le fichier n'a pas changé depuis cette date, le serveur répond '304 Not Modified' sans renvoyer le corps, économisant la bande passante.",
            "If-Modified-Since: Thu, 02 Oct 2015 11:49:26 GMT",
        ),
        HeaderExplanation(
            "ETag",
            "Réponse",
            "Cache HTTP",
            "Empreinte unique (Entity Tag) identifiant une version précise du contenu d'une ressource.",
            "Nouveauté HTTP/1.1 : change dès que le fichier est modifié, même dans la même seconde. Utilisé avec If-None-Match.",
            'ETag: "3d30574-83-491dfc46"',
        ),
        HeaderExplanation(
            "If-None-Match",
            "Requête",
            "Cache HTTP",
            "Rend la requête GET conditionnelle à la non-correspondance de l'ETag.",
            "Si l'ETag actuel du serveur est identique à If-None-Match, le serveur renvoie immédiatement '304 Not Modified' sans corps.",
            'If-None-Match: "3d30574-83-491dfc46"',
        ),
        HeaderExplanation(
            "Via",
            "Requête & Réponse",
            "Proxy",
            "Trace les serveurs intermédiaires (proxys, passerelles) traversés par le message.",
            "Ajouté automatiquement par le forward proxy local WebLab pour signaler sa présence protocolaire.",
            "Via: 1.1 WebLab-Proxy",
        ),
        HeaderExplanation(
            "Transfer-Encoding",
            "Réponse",
            "Corps du message",
            "Mécanisme d'encodage de transport HTTP/1.1 (notamment chunked / par blocs).",
            "Permet d'envoyer un contenu dynamique par blocs précédés de leur taille en hexadécimal et terminés par un bloc de taille 0, tout en gardant la connexion Keep-Alive.",
            "Transfer-Encoding: chunked",
        ),
        HeaderExplanation(
            "Keep-Alive",
            "Requête & Réponse",
            "Transport TCP",
            "Paramètres de maintien de la connexion persistante (délai timeout et nombre max de requêtes).",
            "Précise combien de secondes le serveur accepte d'attendre la requête suivante sur la même socket TCP.",
            "Keep-Alive: timeout=15, max=100",
        ),
        HeaderExplanation(
            "Referer",
            "Requête",
            "Navigation",
            "URL de la page d'origine contenant le lien ou le formulaire ayant déclenché la requête.",
            "Exploité dans les fichiers de logs Web pour analyser la provenance des visiteurs et le parcours dans le site.",
            "Referer: http://127.0.0.1:18080/exercice/social.html",
        ),
    ]
}


HTTP_STATUS_KNOWLEDGE: dict[int, StatusExplanation] = {
    s.code: s
    for s in [
        StatusExplanation(
            200,
            "OK",
            "Succès",
            "2xx Succès",
            "La requête a été reçue, comprise et traitée avec succès. Le corps contient la ressource demandée (sauf pour HEAD).",
            "Chargement initial de social.html, style.css, logo.png, rs.jpg ou rechargement après modification de ressource.",
        ),
        StatusExplanation(
            201,
            "Created",
            "Créé",
            "2xx Succès",
            "La requête a abouti et une nouvelle ressource a été créée sur le serveur.",
            "Envoi d'un formulaire POST (ex. login.cgi ou choix.php) ou dépôt d'un fichier avec la méthode PUT.",
        ),
        StatusExplanation(
            202,
            "Accepted",
            "Accepté",
            "2xx Succès",
            "La requête a été interprétée correctement, mais son traitement asynchrone n'est pas encore achevé.",
            "Question Q5 de l'exercice social.html du cours : traitement différé côté serveur.",
        ),
        StatusExplanation(
            204,
            "No Content",
            "Pas de contenu",
            "2xx Succès",
            "La requête a parfaitement abouti, mais le serveur n'envoie aucun corps d'entité en retour.",
            "Question Q6 de l'exercice social.html ou suppression réussie sans page HTML de retour.",
        ),
        StatusExplanation(
            206,
            "Partial Content",
            "Contenu partiel",
            "2xx Succès",
            "Seule une plage d'octets demandée (en-tête Range) est retournée par le serveur.",
            "Téléchargement partiel d'une image (ex. CA.jpg dans le TD du Chapitre II).",
        ),
        StatusExplanation(
            301,
            "Moved Permanently",
            "Déplacé définitivement",
            "3xx Redirection",
            "La ressource a été définitivement transférée vers la nouvelle URL indiquée dans l'en-tête Location.",
            "Question Q3 de l'exercice social.html : transfert permanent de /exercice/ vers /exercices/.",
        ),
        StatusExplanation(
            302,
            "Found",
            "Déplacé temporairement",
            "3xx Redirection",
            "La ressource réside temporairement à une autre adresse précisée par l'en-tête Location.",
            "Question Q2 de l'exercice social.html : changement d'adresse temporaire.",
        ),
        StatusExplanation(
            304,
            "Not Modified",
            "Non modifié",
            "3xx Redirection / Cache",
            "La ressource n'a subi aucune modification depuis la version en cache (vérifiée via If-Modified-Since ou If-None-Match). Aucun corps n'est renvoyé.",
            "Revalidation d'un cache expiré ou no-cache : économise le transfert des images et feuilles CSS.",
        ),
        StatusExplanation(
            400,
            "Bad Request",
            "Requête incorrecte",
            "4xx Erreur Client",
            "La syntaxe de la requête HTTP est malformée ou un en-tête obligatoire (comme Host en HTTP/1.1) est absent.",
            "Requête HTTP/1.1 envoyée sans en-tête Host ou ligne de requête invalide.",
        ),
        StatusExplanation(
            401,
            "Unauthorized",
            "Non autorisé",
            "4xx Erreur Client",
            "Une authentification auprès du serveur Web est requise. Accompagné de l'en-tête WWW-Authenticate.",
            "Accès à un répertoire protégé Apache (.htaccess / AuthType Basic) sans en-tête Authorization valide.",
        ),
        StatusExplanation(
            403,
            "Forbidden",
            "Interdit",
            "4xx Erreur Client",
            "Le serveur a compris la requête mais refuse catégoriquement l'accès (filtrage IP/domaine ou droits insuffisants).",
            "Directive Apache 'Deny from all' ou domaine bloqué par politique de sécurité.",
        ),
        StatusExplanation(
            404,
            "Not Found",
            "Non trouvé",
            "4xx Erreur Client",
            "Aucune ressource ne correspond à l'URL demandée sur le serveur.",
            "Demande d'une image pas encore hébergée à la date donnée ou fichier inexistant.",
        ),
        StatusExplanation(
            405,
            "Method Not Allowed",
            "Méthode non autorisée",
            "4xx Erreur Client",
            "La méthode HTTP employée est interdite pour cette ressource (ex. DELETE sur une page en lecture seule).",
            "Restriction Apache <Limit GET HEAD> refusant POST ou DELETE.",
        ),
        StatusExplanation(
            407,
            "Proxy Authentication Required",
            "Authentification proxy nécessaire",
            "4xx Erreur Client",
            "Le client doit d'abord s'authentifier auprès du serveur Proxy via Proxy-Authorization. Accompagné de Proxy-Authenticate.",
            "Traversée d'un proxy d'entreprise ou universitaire protégé (Basic realm=\"private\").",
        ),
        StatusExplanation(
            408,
            "Request Timeout",
            "Délai de demande écoulé",
            "4xx Erreur Client",
            "Le client a mis trop de temps à transmettre sa requête complète sur la connexion ouverte.",
            "Examen 2017 (5ème requête) : temps d'attente écoulé sans réception complète.",
        ),
        StatusExplanation(
            409,
            "Conflict",
            "Conflit",
            "4xx Erreur Client",
            "La requête ne peut aboutir en raison d'un conflit avec l'état actuel de la ressource sur le serveur.",
            "Examen 2017 (3ème requête) : conflit entre deux ressources ou versions concurrentes.",
        ),
        StatusExplanation(
            500,
            "Internal Server Error",
            "Erreur interne du serveur",
            "5xx Erreur Serveur",
            "Le serveur Web a rencontré une exception ou erreur interne imprévue lors de l'exécution.",
            "Erreur dans un script dynamique CGI/PHP ou mauvaise directive .htaccess.",
        ),
        StatusExplanation(
            501,
            "Not Implemented",
            "Non implémenté",
            "5xx Erreur Serveur",
            "Le serveur ne supporte pas la méthode ou la fonctionnalité HTTP réclamée.",
            "TD Chapitre II : méthode non prise en charge globalement par le serveur.",
        ),
        StatusExplanation(
            502,
            "Bad Gateway",
            "Mauvaise passerelle / Erreur de routeur",
            "5xx Erreur Serveur",
            "Le serveur agissant comme proxy ou passerelle a reçu une réponse invalide du serveur amont.",
            "Proxy tentant de joindre un serveur Web amont défaillant ou injoignable.",
        ),
        StatusExplanation(
            503,
            "Service Unavailable",
            "Service indisponible",
            "5xx Erreur Serveur",
            "Le serveur Web est temporairement incapable de traiter la requête (surcharge ou maintenance).",
            "Examen 2017 (6ème requête) : serveur Web temporairement en maintenance.",
        ),
        StatusExplanation(
            504,
            "Gateway Timeout",
            "Délai d'expiration de l'intermédiaire",
            "5xx Erreur Serveur",
            "Le proxy ou la passerelle n'a pas reçu de réponse à temps de la part du serveur Web amont.",
            "Serveur d'origine trop lent derrière un serveur proxy.",
        ),
    ]
}


DNS_RECORD_TYPES_KNOWLEDGE: list[dict[str, str]] = [
    {
        "type": "A",
        "title": "Adresse IPv4 (4 octets)",
        "description": "Associe un nom de domaine (FQDN) à une adresse IPv4 sur 32 bits.",
        "example": "www.isims.com.  3600  IN  A  91.198.174.232",
    },
    {
        "type": "AAAA",
        "title": "Adresse IPv6 (16 octets)",
        "description": "Associe un nom de domaine à une adresse IPv6 sur 128 bits.",
        "example": "www.isims.com.  3600  IN  AAAA  2620:0:862:ed1a::1",
    },
    {
        "type": "CNAME",
        "title": "Canonical Name (Alias)",
        "description": "Définit un alias pointant vers le nom canonique réel d'une machine.",
        "example": "fr.wikipedia.org.  IN  CNAME  text.wikimedia.org.",
    },
    {
        "type": "MX",
        "title": "Mail Exchange (Messagerie)",
        "description": "Indique les serveurs SMTP du domaine avec une priorité (le plus petit chiffre est prioritaire).",
        "example": "wikimedia.org.  3600  IN  MX  10 mx1001.wikimedia.org.",
    },
    {
        "type": "NS",
        "title": "Name Server (Serveur de noms)",
        "description": "Désigne les serveurs DNS faisant autorité sur la zone ou le sous-domaine.",
        "example": "wikimedia.org.  21600  IN  NS  ns0.wikimedia.org.",
    },
    {
        "type": "PTR",
        "title": "Pointer (Résolution inverse)",
        "description": "Associe une adresse IP à son nom de domaine (enregistrement inverse).",
        "example": "1.0.0.127.in-addr.arpa.  IN  PTR  localhost.",
    },
    {
        "type": "SOA",
        "title": "Start of Authority (Autorité de zone)",
        "description": "Décrit le serveur primaire, l'email technique et les paramètres Serial, Refresh, Retry, Expire, Minimum.",
        "example": "example.org. IN SOA ns1.example.org. admin.example.org. (2026120801 43200 7200 1209600 3600)",
    },
]


def explain_header(name: str) -> HeaderExplanation | None:
    return HTTP_HEADERS_KNOWLEDGE.get(name.strip().lower())


def explain_status(code: int) -> StatusExplanation:
    if code in HTTP_STATUS_KNOWLEDGE:
        return HTTP_STATUS_KNOWLEDGE[code]
    family = f"{code // 100}xx"
    return StatusExplanation(
        code=code,
        phrase_en="HTTP Status",
        phrase_fr="Code HTTP",
        family=family,
        explanation=f"Code de statut HTTP {code} retourné par le serveur.",
        course_use_case="Observation réseau réelle.",
    )
