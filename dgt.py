#!/usr/bin/env python3
"""Descarga las incidencias de la DGT (DATEX II v3.7) y guarda en JSON solo las de Tenerife.

Uso: python3 dgt.py salida.json [archivo.xml]
Si se pasa un archivo XML se usa en lugar de descargarlo (sirve para probar).
"""
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

URL = "https://nap.dgt.es/datex2/v3/dgt/SituationPublication/datex2_v37.xml"
LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = 27.95, 28.62, -16.95, -16.08  # Tenerife
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
SUBTYPES = ("roadMaintenanceType", "accidentType", "abnormalTrafficType", "obstructionType",
            "vehicleObstructionType", "environmentalObstructionType", "poorEnvironmentType",
            "infrastructureDamageType", "constructionWorkType", "generalNetworkManagementType")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def in_tenerife(lat, lon):
    return LAT_MIN < lat < LAT_MAX and LON_MIN < lon < LON_MAX


def parse(data):
    root = ET.fromstring(data)
    items = []
    for rec in root.iter():
        if local(rec.tag) != "situationRecord":
            continue
        fields, points, kms = {}, [], []
        for el in rec.iter():
            text = (el.text or "").strip()
            if len(el) or not text:
                continue
            name = local(el.tag)
            if name == "latitude":
                points.append([float(text), None])
            elif name == "longitude":
                if points and points[-1][1] is None:
                    points[-1][1] = float(text)
            elif name == "kilometerPoint":
                kms.append(float(text))
            else:
                fields.setdefault(name, text)
        points = [p for p in points if p[1] is not None]
        if not points or not any(in_tenerife(la, lo) for la, lo in points):
            continue
        if fields.get("validityStatus", "active") != "active":
            continue
        ends = [points[0]] if len(points) == 1 else [points[0], points[-1]]
        items.append({
            "id": rec.get("id"),
            "kind": (rec.get(XSI_TYPE) or "").split(":")[-1],
            "cause": fields.get("causeType"),
            "sub": next((fields[k] for k in SUBTYPES if k in fields), None),
            "mgmt": fields.get("roadOrCarriagewayOrLaneManagementType"),
            "road": fields.get("roadName") or fields.get("roadNumber"),
            "dir": fields.get("tpegDirection"),
            "km": kms[:1] + kms[-1:] if len(kms) > 1 else kms,
            "muni": fields.get("municipality"),
            "pts": [[round(la, 5), round(lo, 5)] for la, lo in ends],
            "start": fields.get("overallStartTime"),
            "end": fields.get("overallEndTime"),
        })
    return items


def main():
    out = sys.argv[1]
    if len(sys.argv) > 2:
        with open(sys.argv[2], "rb") as f:
            data = f.read()
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "panel-coche (GitHub Actions)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    items = parse(data)
    result = {"t": datetime.now(timezone.utc).isoformat(timespec="seconds"), "items": items}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(items)} incidencias en Tenerife -> {out}")


if __name__ == "__main__":
    main()
