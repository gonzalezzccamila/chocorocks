"""Precios de los insumos de Chocorocks en supermercados, sin inteligencia artificial.

Consulta el buscador público de cada súper (los que funcionan con VTEX devuelven JSON),
elige el producto más barato por kilo/litro/unidad que cumpla los filtros de lista.json
y agrega una fila por insumo y súper a datos-precios/historial.csv.
También deja datos-precios/ultima-corrida.md con lo que encontró, lo que cambió
más de 10 % desde la corrida anterior y lo que no se pudo leer.
Si un súper falla, sigue con los demás y lo anota.
"""
import csv, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "datos-precios"
HIST = CARPETA / "historial.csv"
RESUMEN = CARPETA / "ultima-corrida.md"
ART = timezone(timedelta(hours=-3))

SUPERS = {
    "Día": "https://diaonline.supermercadosdia.com.ar",
    "Carrefour": "https://www.carrefour.com.ar",
    "Jumbo": "https://www.jumbo.com.ar",
    "Disco": "https://www.disco.com.ar",
    "Vea": "https://www.vea.com.ar",
}
CAMPOS = ["fecha", "super", "ingrediente", "producto", "precio", "precio_lista", "cantidad", "unidad", "precio_por_kg_l_o_unidad", "link"]


def normal(t):
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def cumple(nombre, ins):
    n = normal(nombre)
    for palabra in ins["tiene"]:
        if not any(normal(p) in n for p in palabra.split("|")):
            return False
    if ins.get("empieza") and not any(n.startswith(normal(p)) for p in ins["empieza"]):
        return False
    return not any(normal(p) in n for p in ins["no_tiene"])


def cantidad_del_nombre(nombre):
    """Devuelve (cantidad, unidad base) leyendo el nombre: 200 g, 1 kg, 1 l, 500 ml, x30 huevos."""
    n = normal(nombre).replace(",", ".")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(kg|kilo|k\b|gr|g\b|grs|lt|l\b|litro|cc|ml)", n)
    if m:
        v, u = float(m.group(1)), m.group(2)
        if u in ("kg", "kilo", "k"):
            return v * 1000, "g"
        if u in ("gr", "g", "grs"):
            return v, "g"
        if u in ("lt", "l", "litro"):
            return v * 1000, "ml"
        return v, "ml"
    m = re.search(r"(?:x\s*)?(\d+)\s*(?:u\b|un\b|unid|huevos)", n)
    if m:
        return float(m.group(1)), "u"
    return None, None


def pedir(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (precios-insumos)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def buscar_vtex(base, ins):
    q = urllib.parse.quote(ins["buscar"])
    datos = pedir(f"{base}/api/catalog_system/pub/products/search?ft={q}&_from=0&_to=29")
    candidatos = []
    for p in datos:
        nombre = p.get("productName", "")
        if not cumple(nombre, ins):
            continue
        for item in p.get("items", []):
            for s in item.get("sellers", []):
                o = s.get("commertialOffer", {})
                precio, lista = o.get("Price") or 0, o.get("ListPrice") or 0
                if not precio or not o.get("AvailableQuantity", 1):
                    continue
                cant, uni = cantidad_del_nombre(nombre)
                if not cant:
                    mu, um = item.get("measurementUnit"), item.get("unitMultiplier") or 1
                    if mu in ("kg", "Kg", "KG"):
                        cant, uni = um * 1000, "g"
                    elif mu in ("lt", "l", "L"):
                        cant, uni = um * 1000, "ml"
                if not cant:
                    continue
                # Precio de lista (sin promo), como pide la regla de Camila.
                # Jumbo, Disco y Vea a veces mandan un "precio de lista" roto (decenas de veces
                # el precio real). Si el de lista es más del triple, se usa el precio real.
                if lista > precio * 3:
                    lista = 0
                ref = max(precio, lista)
                base_u = 1000 if uni in ("g", "ml") else 1
                candidatos.append({
                    "producto": nombre, "precio": round(precio, 2), "precio_lista": round(ref, 2),
                    "cantidad": cant, "unidad": uni,
                    "precio_por_kg_l_o_unidad": round(ref / cant * base_u, 2),
                    "link": f"{base}/{p.get('linkText', '')}/p",
                })
                break
    if not candidatos:
        return None
    # La presentación más barata por kilo/litro/unidad entre las que cumplen.
    return min(candidatos, key=lambda c: c["precio_por_kg_l_o_unidad"])


def ultimos_precios():
    if not HIST.exists():
        return {}
    ult = {}
    with HIST.open(encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            ult[(fila["super"], fila["ingrediente"])] = float(fila["precio_por_kg_l_o_unidad"])
    return ult


def main():
    lista = json.loads((CARPETA / "lista.json").read_text(encoding="utf-8"))["insumos"]
    hoy = datetime.now(ART).strftime("%d/%m/%Y")
    antes = ultimos_precios()
    filas, fallas, sin_dato, cambios = [], [], [], []
    for sup, base in SUPERS.items():
        ok_super = 0
        for ins in lista:
            try:
                r = buscar_vtex(base, ins)
            except Exception as e:  # el súper no respondió o cambió su página
                fallas.append(f"{sup} · {ins['ingrediente']}: {type(e).__name__} {str(e)[:80]}")
                if ok_super == 0 and len(fallas) >= 3 and all(f.startswith(sup) for f in fallas[-3:]):
                    fallas.append(f"{sup}: dejé de intentar (tres errores seguidos)")
                    break
                continue
            finally:
                time.sleep(0.6)
            if not r:
                sin_dato.append(f"{sup} · {ins['ingrediente']}")
                continue
            ok_super += 1
            fila = {"fecha": hoy, "super": sup, "ingrediente": ins["ingrediente"], **r}
            filas.append(fila)
            previo = antes.get((sup, ins["ingrediente"]))
            if previo:
                var = (r["precio_por_kg_l_o_unidad"] - previo) / previo * 100
                if abs(var) >= 10:
                    cambios.append(f"{ins['ingrediente']} en {sup}: {var:+.0f} % ({previo:,.0f} → {r['precio_por_kg_l_o_unidad']:,.0f})")
    nuevo = not HIST.exists()
    with HIST.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        if nuevo:
            w.writeheader()
        w.writerows(filas)
    # Mejor precio por insumo entre todos los súper (lo que mira la tarea del lunes).
    mejor = {}
    for fl in filas:
        k = fl["ingrediente"]
        if k not in mejor or fl["precio_por_kg_l_o_unidad"] < mejor[k]["precio_por_kg_l_o_unidad"]:
            mejor[k] = fl
    lineas = [f"# Precios del súper · {hoy}", "", f"Filas leídas: {len(filas)} · súper consultados: {', '.join(SUPERS)}", "",
              "## Más barato por insumo (precio de lista, por kg, litro o unidad)", "",
              "| Insumo | Súper | Producto | Precio | Por kg/l/u |", "|---|---|---|---|---|"]
    for k, fl in sorted(mejor.items()):
        lineas.append(f"| {k} | {fl['super']} | {fl['producto']} | ${fl['precio_lista']:,.0f} | ${fl['precio_por_kg_l_o_unidad']:,.0f} |")
    lineas += ["", "## Cambios de 10 % o más desde la corrida anterior", ""] + ([f"- {c}" for c in cambios] or ["- Ninguno"])
    lineas += ["", "## Sin producto que cumpla los filtros", ""] + ([f"- {s}" for s in sin_dato] or ["- Ninguno"])
    lineas += ["", "## Súper que no respondieron", ""] + ([f"- {x}" for x in fallas] or ["- Ninguno"])
    RESUMEN.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))
    if not filas:
        sys.exit(1)


if __name__ == "__main__":
    main()
