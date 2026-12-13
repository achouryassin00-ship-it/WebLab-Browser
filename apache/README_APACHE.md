# Administration Apache 2.4 — Démonstration complémentaire WebLab Browser

Ce dossier contient une configuration **Apache 2.4** complète et autonome illustrant toutes les directives étudiées dans le **Chapitre III (`Ch3-23.pdf`)** et l'**Examen 2017 (`Exercice2017+.pdf`)** du professeur **Mohamed Hadj Kacem**, **sans modifier aucune configuration système existante**.

## Notions du cours démontrées

1. **`VirtualHost` & `ServerName`** : Hébergement du site virtuel `www.isims.local` sur `127.0.0.1:8088`.
2. **`DocumentRoot` & `DirectoryIndex`** : Définition de l'arborescence Web racine et de la page par défaut (`social.html`).
3. **`CustomLog` (AccessLog) & `ErrorLog`** : Journalisation au format Apache `combined` (IP, date, requête, statut, octets, `Referer`, `User-Agent`).
4. **Authentification Basic (`AuthType Basic`)** : Utilisation de `AuthName`, `AuthUserFile` ([htpasswd.example](file:///C:/Users/DELL/Desktop/WebLab-Browser/apache/htpasswd.example)) et `AuthGroupFile` ([htgroup.example](file:///C:/Users/DELL/Desktop/WebLab-Browser/apache/htgroup.example)).
5. **`.htaccess` & `AllowOverride`** : Activation (`AllowOverride All` pour `Admin` et `Chef`) vs interdiction (`AllowOverride None` pour `Emp`).
6. **Protection granulaire des répertoires (`<Directory>`, `<Limit>`, `Options`)** :
   - `/Admin` : `Options +ExecCGI +Includes +Indexes`, méthodes `GET POST HEAD DELETE`, réservé à `Require user Admin`.
   - `/Client/Chef` : `AllowOverride All`, `Options +Indexes`, méthodes `GET HEAD POST`, réservé à `Require group Chef`.
   - `/Client/Emp` : `AllowOverride None`, `Options -ExecCGI +IncludesNOEXEC` (désactive `#exec` SSI dangereux), méthodes `GET POST`, réservé à `Require group Emp`.
7. **Redirections (`Redirect 301` et `Redirect 302`) et `Alias`** : Routage transparent de `/exercice` vers `/exercices`.

## Comment tester avec une installation locale d'Apache 2.4 (facultatif)

1. Vérifier la syntaxe du fichier de configuration :
   ```powershell
   httpd -t -f "C:/Users/DELL/Desktop/WebLab-Browser/apache/httpd-weblab-vhost.conf"
   ```
   *(ou en incluant `Include "C:/Users/DELL/Desktop/WebLab-Browser/apache/httpd-weblab-vhost.conf"` à la fin d'un `httpd.conf` de test).*
2. Régénérer un mot de passe réel avec l'outil `htpasswd` fourni avec Apache :
   ```powershell
   htpasswd -b "C:/Users/DELL/Desktop/WebLab-Browser/apache/htpasswd.example" mohamed hkm4c
   ```
3. Ouvrir ensuite `http://127.0.0.1:8088/social.html` directement dans **WebLab Browser** pour observer les en-têtes `Server: Apache/2.4...`, `WWW-Authenticate` et les échanges dans l'inspecteur réseau et le générateur de diagrammes !
