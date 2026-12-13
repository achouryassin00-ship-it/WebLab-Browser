"""Module de résolution DNS réelle (IPv4 A, IPv6 AAAA, PTR inverse, FQDN, TLD et temps de résolution)."""

from __future__ import annotations

import socket
import time
from urllib.parse import urlparse

from weblab.models.network_models import DnsResolutionResult
from weblab.storage.database import DatabaseManager


class DnsResolver:
    """Résolveur DNS réel basé sur la pile réseau du système d'exploitation."""

    def __init__(self, db: DatabaseManager | None = None) -> None:
        self.db = db
        self.total_resolutions = 0
        self.total_elapsed_ms = 0.0

    @staticmethod
    def extract_hostname(target: str) -> str:
        raw = target.strip()
        if "://" in raw:
            parsed = urlparse(raw)
            host = parsed.hostname or raw
        else:
            host = raw.split("/")[0].split(":")[0]
        return host.strip().rstrip(".")

    def resolve(self, target: str) -> DnsResolutionResult:
        hostname = self.extract_hostname(target)
        if not hostname:
            return DnsResolutionResult(
                hostname="",
                fqdn="",
                tld="",
                canonical_name="",
                error="Nom d'hôte vide.",
            )

        fqdn = f"{hostname}."
        parts = hostname.split(".")
        tld = f".{parts[-1]}" if len(parts) > 1 and not parts[-1].isdigit() else "(local / IP)"

        ipv4_list: list[str] = []
        ipv6_list: list[str] = []
        canonical = hostname
        reverse_ptr = ""
        error_msg = ""

        t0 = time.perf_counter()
        try:
            flags = getattr(socket, "AI_CANONNAME", 0)
            infos = socket.getaddrinfo(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM, 0, flags)
            for family, _socktype, _proto, canonname, sockaddr in infos:
                if canonname:
                    canonical = canonname
                ip = sockaddr[0]
                if family == socket.AF_INET and ip not in ipv4_list:
                    ipv4_list.append(ip)
                elif family == socket.AF_INET6 and ip not in ipv6_list:
                    # Nettoyer un éventuel identifiant d'interface %eth0/%12
                    clean_v6 = ip.split("%")[0]
                    if clean_v6 not in ipv6_list:
                        ipv6_list.append(clean_v6)
        except socket.gaierror as exc:
            error_msg = f"Échec de résolution DNS : {exc}"
        except Exception as exc:
            error_msg = f"Erreur DNS : {exc}"
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # Tentative de résolution inverse PTR sur la première IP trouvée
        primary_ip = ipv4_list[0] if ipv4_list else (ipv6_list[0] if ipv6_list else "")
        if primary_ip:
            try:
                ptr_host, _aliases, _ips = socket.gethostbyaddr(primary_ip)
                reverse_ptr = f"{ptr_host}."
            except Exception:
                reverse_ptr = "(Aucun enregistrement PTR inverse)"

        if not error_msg:
            self.total_resolutions += 1
            self.total_elapsed_ms += elapsed_ms

        result = DnsResolutionResult(
            hostname=hostname,
            fqdn=fqdn,
            tld=tld,
            canonical_name=canonical,
            ipv4_addresses=ipv4_list,
            ipv6_addresses=ipv6_list,
            reverse_ptr=reverse_ptr,
            elapsed_ms=elapsed_ms,
            error=error_msg,
        )

        if self.db is not None:
            self.db.add_dns_record(
                hostname=hostname,
                fqdn=fqdn,
                tld=tld,
                ipv4=ipv4_list,
                ipv6=ipv6_list,
                reverse_ptr=reverse_ptr,
                elapsed_ms=elapsed_ms,
                error=error_msg,
            )
        return result

    @property
    def average_ms(self) -> float:
        if self.total_resolutions == 0:
            return 0.0
        return round(self.total_elapsed_ms / self.total_resolutions, 2)
