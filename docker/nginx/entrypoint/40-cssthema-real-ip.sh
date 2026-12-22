#!/bin/sh
# Schrijft wie wat mag, per adres van de verbinding zelf. Twee aparte lijsten, komma- of
# spatiegescheiden IP's/CIDR's:
#
# TRUSTED_PROXIES: wie het dashboard en de api mag bereiken ($ct_trusted_peer: 1 als de
# TCP-verbinding van zo'n adres of van deze machine zelf komt; cssthema.conf laat /api/ alleen
# dan toe). Standaard alleen Docker-netwerken (172.16.0.0/12). Staat het dashboard achter
# Authentik, zet dan alleen NPM hier: wie poort 80 rechtstreeks bereikt, omzeilt Authentik zo
# niet. Open je het dashboard op het LAN (DASHBOARD_HOST is het IP van deze machine), zet dan
# het netwerk van je pc hier, bv. TRUSTED_PROXIES=192.0.2.0/24.
#
# REAL_IP_PROXIES: van wie nginx het adres van de client in X-Forwarded-For overneemt (voor de
# limieten, de auditlog en de aanmeldingen). Alleen het adres van de reverse proxy zelf, nooit
# een netwerk met gewone toestellen: die kunnen de header zelf invullen. Leeg: de losse adressen
# uit TRUSTED_PROXIES (dus niet de netwerken).
#
# En $ct_http_allowed uit HTTP_ALLOW_FROM (pentest 13/12): wie poort 80 mag bereiken, op het
# adres van de verbinding zelf. Leeg (standaard) is iedereen, zoals vroeger. Zet je het, dan
# NPM en het netwerk van je pc, bv. HTTP_ALLOW_FROM=192.0.2.0/24,198.51.100.5; deze machine
# zelf (127.0.0.1, ::1) mag altijd. Alle andere verbindingen sluit nginx zonder antwoord (444).
set -eu
out=${CSSTHEMA_REAL_IP_CONF:-/etc/nginx/conf.d/00-real-ip.conf}
proxies=$(printf %s "${TRUSTED_PROXIES:-172.16.0.0/12}" | tr ',' ' ')
allow=$(printf %s "${HTTP_ALLOW_FROM:-}" | tr ',' ' ')
geo=""
check() { # check NAAM WAARDE
    case "$2" in
        *[!0-9A-Fa-f.:/]*)
            echo "40-cssthema-real-ip.sh: invalid value in $1: $2" >&2
            exit 1
            ;;
    esac
}
# Eén adres (geen netwerk)?
single() {
    case "$1" in
        *:*/128 | *.*/32) return 0 ;;
        */*) return 1 ;;
    esac
}
networks=""
if [ -n "${REAL_IP_PROXIES:-}" ]; then
    real_ip=$(printf %s "$REAL_IP_PROXIES" | tr ',' ' ')
else
    real_ip=""
    for cidr in $proxies; do
        if single "$cidr"; then real_ip="$real_ip $cidr"; else networks="$networks $cidr"; fi
    done
fi
if [ -n "$networks" ]; then
    echo "40-cssthema-real-ip.sh: X-Forwarded-For is not used from the network(s)$networks;" \
        "behind a reverse proxy, set REAL_IP_PROXIES to its IP address" >&2
fi
{
    echo "# Gegenereerd door 40-cssthema-real-ip.sh uit TRUSTED_PROXIES en REAL_IP_PROXIES."
    for cidr in $proxies; do
        check TRUSTED_PROXIES "$cidr"
        case "$cidr" in
            127.0.0.1 | 127.0.0.1/32 | ::1 | ::1/128) ;; # staat al in de geo hieronder
            *) geo="$geo    $cidr 1;
" ;;
        esac
    done
    for cidr in $real_ip; do
        check REAL_IP_PROXIES "$cidr"
        echo "set_real_ip_from $cidr;"
    done
    echo
    # $realip_remote_addr: het adres van de verbinding zelf. $remote_addr is na real_ip al
    # de client uit X-Forwarded-For, en die kan iedereen verzinnen.
    # shellcheck disable=SC2016 # nginx-variabelen, geen shell
    echo 'geo $realip_remote_addr $ct_trusted_peer {'
    echo "    default 0;"
    echo "    127.0.0.1 1;"
    echo "    ::1 1;"
    printf %s "$geo"
    echo "}"
    echo
    # shellcheck disable=SC2016 # nginx-variabelen, geen shell
    echo 'geo $realip_remote_addr $ct_http_allowed {'
    if [ -z "$allow" ]; then
        echo "    default 1;"
    else
        echo "    default 0;"
        echo "    127.0.0.1 1;"
        echo "    ::1 1;"
        for cidr in $allow; do
            check HTTP_ALLOW_FROM "$cidr"
            case "$cidr" in
                127.0.0.1 | 127.0.0.1/32 | ::1 | ::1/128) ;;
                *) echo "    $cidr 1;" ;;
            esac
        done
    fi
    echo "}"
} >"$out"
