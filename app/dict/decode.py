"""Décodage ASN.1 d'un event RRC (LTE ou NR) via pycrate + aplatissement
en liste `(path, value)`. Logique dérivée de
`/home/devmat/BC4/decoder-archive/build_dict.py` — la deny-list `DENY`
(regex d'identités d'abonné) et le `walk()` sont RÉUTILISÉS tels quels.

Table PDU :
- LTE : 6 canaux (BCCH-BCH/2, BCCH-SCH/2, CCCH/1, CCCH/2, DCCH/1, DCCH/2).
- NR  : mêmes 6 canaux + IEs capability (`UE-NR-Capability IE`,
  `UE-MRDC-Capability IE`, `FreqBandList IE`).

Band mapping EARFCN → bande (6 bornes LTE FR), repris de l'archive.
L'archive utilise `OPS` 5 PLMN ; ici on délègue l'opérateur à
`bc4_enrich.PLMN_TO_OPERATOR` (table FR plus large, 11 PLMN).

Jamais d'invention : un message dont le canal/direction n'est pas dans
la table PDU sort `error="canal inconnu"`. Un décodage pycrate qui
plante sort `error="échec"` — l'event est compté dans `n_params_failed`,
PAS inséré en base. Pas de masquage silencieux.
"""
from __future__ import annotations

import re
from typing import Any, Iterator

# ---------------------------------------------------------------------------
# Deny-list identités d'abonné : regex EXACTE de l'archive
# (`/home/devmat/BC4/decoder-archive/build_dict.py` ligne 14-16).
# INTERDICTION DE MODIFIER cette regex sans fermer formellement un écart.
# ---------------------------------------------------------------------------
DENY = re.compile(
    r"ue-Identity|s-TMSI|m-TMSI|mmec|imsi|randomValue|newUE-Identity|c-RNTI|shortMAC|"
    r"dedicatedInfoNAS|registeredMME|gummei|nextHopChaining|ue-CapabilityRAT-Container|"
    r"ueCapabilityRAT|lateNonCriticalExtension|nonCriticalExtension$|ng-5G-S-TMSI|"
    r"fullI-RNTI|shortI-RNTI|dedicatedNAS|registeredAMF|guami",
    re.I,
)

# Clés « conteneur » à aplatir sans contribuer au path (CHOICE/wrapper).
DROP = {"message", "c1", "criticalExtensions"}

# 0.45.1 — CHOICE qui doivent émettre une FEUILLE (nom = parent, valeur
# = alt_name) EN PLUS de walker l'intérieur. Permet d'avoir
# ``drx-Config = setup / release`` et ``longDRX-CycleStartOffset = sf160``
# comme vraies feuilles dict v2, distribuables.
_CHOICE_EMIT_VALUE: set[str] = {
    "drx-Config",
    "longDRX-CycleStartOffset",
    "shortDRX",
    "triggerQuantity",
    "reportQuantity",
    "rlc-Config",
    "headerCompression",
    "phr-Config",
    "measObject",
    "reportConfig",
    "triggerType",
    "eventId",
    "a1-Threshold",
    "a2-Threshold",
    "a4-Threshold",
    "a5-Threshold1",
    "a5-Threshold2",
    "cqi-ReportPeriodic",
    "soundingRS-UL-ConfigDedicated",
    "antennaInfo",
    "schedulingRequestConfig",
    "redirectedCarrierInfo",
    "nr-Config-r15",
    "rlf-TimersAndConstants",
    "speedStatePars",
    "measGapConfig",
    "gapOffset",
}

# No RRC message is skipped before decoding. Owner decision 2026-12-02 13:22:
# when ``include_sensitive`` is requested by the Signaling inspector, every
# identity-bearing leaf and its decoded value is emitted unchanged. Skipping
# Paging here used to hide both identity and non-identity fields.
SKIP_MSG: set[str] = set()


# ---------------------------------------------------------------------------
# Bande via EARFCN LTE (bornes archive + extension). Dérivation NR = ARFCN
# déléguée à `bc4_enrich.band_from_freq`.
_LTE_BANDS: list[tuple[int, int, str]] = [
    (0, 599, "B1"),
    (1200, 1949, "B3"),
    (2750, 3449, "B7"),
    (3450, 3799, "B8"),
    (6150, 6449, "B20"),
    (9210, 9659, "B28"),
]


def band_from_earfcn(earfcn: Any) -> str | None:
    try:
        e = int(str(earfcn).strip())
    except (TypeError, ValueError):
        return None
    for lo, hi, b in _LTE_BANDS:
        if lo <= e <= hi:
            return b
    return None


# ---------------------------------------------------------------------------
# Walk aplati — repris de l'archive (`walk()`, lignes 28-54). On préserve :
# - le filtrage DENY sur chaque clé (dict + CHOICE),
# - l'aplatissement des conteneurs DROP (nommés `message`/`c1`/
#   `criticalExtensions`) sans contribuer au path,
# - l'émission des BIT STRING courts en binaire (`0b…`), des BIT STRING
#   longs en `bits(n)`, et des champs à valeur `None` comme `"présent"`.
# ---------------------------------------------------------------------------
def walk(
    v: Any,
    path: list[str],
    out: list[tuple[list[str], Any]],
    *,
    include_sensitive: bool = False,
) -> None:
    if isinstance(v, dict):
        for k, x in v.items():
            if k in DROP:
                walk(x, path, out, include_sensitive=include_sensitive)
            elif include_sensitive or not DENY.search(k):
                walk(x, path + [k], out, include_sensitive=include_sensitive)
    elif isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], str):
        if v[0] in DROP:
            walk(v[1], path, out, include_sensitive=include_sensitive)
        elif include_sensitive or not DENY.search(v[0]):
            if v[1] is None:
                out.append((path, v[0]))
            else:
                # 0.45.1 — CHOICE → VALUE sur les CHOICE spécifiques du
                # spec dict v2 : on émet UNE feuille à ``path`` dont la
                # valeur est l'alt_name (ex. ``drx-Config = setup``,
                # ``longDRX-CycleStartOffset = sf160``), ET on walk
                # l'intérieur sous ``path + [alt_name]`` pour garder la
                # structure. Le dict v2 collapse l'alt_name dans
                # param_key (côté enrich_v2).
                if path and path[-1] in _CHOICE_EMIT_VALUE:
                    out.append((path, v[0]))
                walk(v[1], path + [v[0]], out, include_sensitive=include_sensitive)
    elif isinstance(v, list):
        # 0.42.0 — PLMN MCC/MNC = SEQUENCE SIZE (3) OF MCC-MNC-Digit.
        # Pycrate renvoie une liste d'entiers 0..9 ; on la concatène en
        # UNE chaîne (ex. [2,0,8] → "208"), sinon l'`UniqueConstraint
        # (project_id, stg_event_id, path)` ne garde que le premier digit
        # et on perd l'identité PLMN (bug 0.41.0, exposé par l'audit SIB1).
        if v and all(isinstance(x, int) and 0 <= x <= 9 for x in v):
            out.append((path, "".join(str(x) for x in v)))
            return
        # 0.45.1 — SEQUENCE OF structures : préserver l'index [i] dans le
        # path pour éviter que l'UniqueConstraint ne drop les feuilles
        # dupliquées entre éléments (reportConfig[0] ≠ reportConfig[1]).
        # Pour les listes de scalaires (plus de 9), on fallback au walk
        # plat historique.
        is_struct_list = any(isinstance(x, (dict, tuple)) for x in v)
        if is_struct_list:
            for i, x in enumerate(v):
                walk(x, path + [f"[{i}]"], out, include_sensitive=include_sensitive)
        else:
            for x in v:
                walk(x, path, out, include_sensitive=include_sensitive)
    elif isinstance(v, (bytes, bytearray)):
        if include_sensitive and path:
            # JSON cannot carry bytes directly. Hex is a lossless textual
            # representation of the decoded bytes, not a redaction marker.
            out.append((path, bytes(v).hex().upper()))
        return
    elif isinstance(v, tuple):
        # BIT STRING pycrate = (val:int, len:int).
        # 0.44.0 (G9) — TOUTE longueur de BIT STRING → **entier décimal**.
        # L'ancien émetteur « 0b… » pour BIT STRING courts (≤16 bits)
        # créait 2319 lignes param_occurrence inutilisables côté KPI
        # (TAC rendu `0b0001011100011001` au lieu de `5913`). On émet
        # systématiquement la valeur entière.
        if len(v) == 2 and isinstance(v[0], int) and isinstance(v[1], int):
            out.append((path, str(v[0])))
        else:
            out.append((path, str(v)))
    elif v is None:
        out.append((path, "présent"))
    else:
        out.append((path, v))


def path_matches_deny(path: list[str]) -> bool:
    """Filet final : un path aplati complet NE doit JAMAIS contenir un
    segment qui matche DENY. Même règle, deux niveaux (walk + ici).
    """
    for seg in path:
        if DENY.search(seg):
            return True
    return False


# ---------------------------------------------------------------------------
# Résolution de la table PDU pycrate (lazy — évite d'importer pycrate à
# l'import du module si le code ne décode pas).
# ---------------------------------------------------------------------------
_PDU_CACHE: dict[str, dict] = {}


def _lte_pdu_table() -> dict:
    if "LTE" in _PDU_CACHE:
        return _PDU_CACHE["LTE"]
    from pycrate_asn1dir.RRCLTE import EUTRA_RRC_Definitions as D

    table = {
        ("BCCH-BCH", "2"): D.BCCH_BCH_Message,
        ("BCCH-SCH", "2"): D.BCCH_DL_SCH_Message,
        ("PCCH", "2"): D.PCCH_Message,
        ("CCCH", "2"): D.DL_CCCH_Message,
        ("CCCH", "1"): D.UL_CCCH_Message,
        ("DCCH", "2"): D.DL_DCCH_Message,
        ("DCCH", "1"): D.UL_DCCH_Message,
    }
    _PDU_CACHE["LTE"] = table
    return table


def _nr_pdu_table() -> dict:
    if "NR" in _PDU_CACHE:
        return _PDU_CACHE["NR"]
    from pycrate_asn1dir.RRCNR import NR_RRC_Definitions as N

    table = {
        ("BCCH-BCH", "2"): N.BCCH_BCH_Message,
        ("BCCH-SCH", "2"): N.BCCH_DL_SCH_Message,
        ("CCCH", "1"): N.UL_CCCH_Message,
        ("CCCH", "2"): N.DL_CCCH_Message,
        ("DCCH", "1"): N.UL_DCCH_Message,
        ("DCCH", "2"): N.DL_DCCH_Message,
    }
    _PDU_CACHE["NR"] = table
    return table


def _nr_direct_pdu_table() -> dict:
    if "NR_DIRECT" in _PDU_CACHE:
        return _PDU_CACHE["NR_DIRECT"]
    from pycrate_asn1dir.RRCNR import NR_RRC_Definitions as N

    table = {
        # Vega emits these already stripped from their DCCH envelope and does
        # not publish a channel.  Decoding them as DL/UL-DCCH would consume
        # the first payload bits as the envelope CHOICE and corrupt the PER
        # bit alignment, so resolve the concrete ASN.1 type by message name.
        "RRCReconfiguration message": N.RRCReconfiguration,
        "RRCReconfigurationComplete message": N.RRCReconfigurationComplete,
        "RadioBearerConfig IE": N.RadioBearerConfig,
        "UE-NR-Capability IE": N.UE_NR_Capability,
        "UE-MRDC-Capability IE": N.UE_MRDC_Capability,
        "FreqBandList IE": N.FreqBandList,
    }
    _PDU_CACHE["NR_DIRECT"] = table
    return table


def resolve_pdu(system: str, channel: str | None, direction: str | None, message: str) -> Any | None:
    """Retourne le PDU pycrate pour (system, channel, direction) ou None."""
    if system == "LTE":
        return _lte_pdu_table().get((channel or "", direction or ""))
    if system == "NR":
        # Some Vega records contain a concrete message/IE payload without
        # its channel envelope, so the message name is the only sound proof
        # of the ASN.1 root type.
        direct = _nr_direct_pdu_table().get(message)
        if direct is not None:
            return direct
        return _nr_pdu_table().get((channel or "", direction or ""))
    return None


# ---------------------------------------------------------------------------
# Décodage event + aplatissement
# ---------------------------------------------------------------------------
def decode_event(
    system: str,
    channel: str | None,
    direction: str | None,
    message: str | None,
    payload_hex: str | None,
) -> dict:
    """Décode un event RRC. Retourne :
      - `ok=True`, `paths=[(path:list[str], value:Any), …]` si décodé,
      - `ok=False`, `error="skip"|"canal inconnu"|"échec"|"no_payload"`
        sinon. Jamais d'exception propagée.
    """
    msg = (message or "").strip()
    if not msg:
        return {"ok": False, "error": "no_message"}
    if msg in SKIP_MSG:
        return {"ok": False, "error": "skip"}
    if not payload_hex:
        return {"ok": False, "error": "no_payload"}
    pdu = resolve_pdu(system, channel, direction, msg)
    if pdu is None:
        return {"ok": False, "error": "canal inconnu"}
    try:
        payload = bytes.fromhex(payload_hex.strip())
    except ValueError:
        return {"ok": False, "error": "hex invalide"}
    try:
        pdu.from_uper(payload)
        value = pdu.get_val()
    except Exception:
        return {"ok": False, "error": "échec"}
    out: list[tuple[list[str], Any]] = []
    walk(value, [], out)
    return {"ok": True, "paths": out}


def iter_params_from_event(
    system: str,
    channel: str | None,
    direction: str | None,
    message: str | None,
    payload_hex: str | None,
) -> Iterator[tuple[str, Any]]:
    """Itère les paires `(path_str, value_raw)` d'un event, après deny-list.
    Les paths vides sont ignorés. Les paths dont un segment matche DENY
    sont rejetés silencieusement (compté par l'appelant).
    """
    res = decode_event(system, channel, direction, message, payload_hex)
    if not res.get("ok"):
        return
    for path, val in res["paths"]:
        if not path:
            continue
        if path_matches_deny(path):
            continue
        yield "/".join(path), val
