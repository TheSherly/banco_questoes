from __future__ import annotations

import re
import struct
from pathlib import Path
import pymupdf


STANDARD_VERDANA_FALLBACK_GIDS: dict[int, str] = {
    3: " ",
    9: "&",
    61: "Z",
    97: "~",
    129: "ü",
    199: "—",
    240: "fi",
    241: "fl",
}


def _parse_ttf_tables(data: bytes) -> tuple[int, dict[int, int], dict[int, int], dict[int, bytes]]:
    if len(data) < 12:
        return 0, {}, {}, {}
    num_tables = struct.unpack(">H", data[4:6])[0]
    tables: dict[str, tuple[int, int]] = {}
    for i in range(num_tables):
        off = 12 + i * 16
        if off + 16 > len(data):
            break
        tag, _, toff, tlen = struct.unpack(">4sIII", data[off : off + 16])
        tables[tag.decode("latin1", errors="ignore")] = (toff, tlen)

    if "head" not in tables or "maxp" not in tables or "loca" not in tables or "glyf" not in tables:
        return 0, {}, {}, {}

    head_off = tables["head"][0]
    loca_fmt = struct.unpack(">h", data[head_off + 50 : head_off + 52])[0]
    maxp_ng = struct.unpack(">H", data[tables["maxp"][0] + 4 : tables["maxp"][0] + 6])[0]
    loca_off = tables["loca"][0]

    if loca_fmt == 0:
        offsets = [
            struct.unpack(">H", data[loca_off + i * 2 : loca_off + i * 2 + 2])[0] * 2
            for i in range(maxp_ng + 1)
        ]
    else:
        offsets = [
            struct.unpack(">I", data[loca_off + i * 4 : loca_off + i * 4 + 4])[0]
            for i in range(maxp_ng + 1)
        ]

    glyf_off = tables["glyf"][0]
    glyfs = {
        g: data[glyf_off + offsets[g] : glyf_off + offsets[g + 1]]
        for g in range(maxp_ng)
        if offsets[g + 1] > offsets[g]
    }

    c2g: dict[int, int] = {}
    u2g: dict[int, int] = {}
    if "cmap" in tables:
        coff = tables["cmap"][0]
        _, nsub = struct.unpack(">HH", data[coff : coff + 4])
        for i in range(nsub):
            pid, eid, soff = struct.unpack(">HHI", data[coff + 4 + i * 8 : coff + 12 + i * 8])
            sub = data[coff + soff :]
            fmt = struct.unpack(">H", sub[:2])[0]
            if pid == 1 and fmt == 0 and len(sub) >= 262:
                for c, g in enumerate(sub[6:262]):
                    if g:
                        c2g[c] = g
            elif pid == 3 and eid == 1 and fmt == 4:
                seg_count = struct.unpack(">H", sub[6:8])[0] // 2
                end_code = struct.unpack(f">{seg_count}H", sub[14 : 14 + 2 * seg_count])
                start_code = struct.unpack(f">{seg_count}H", sub[16 + 2 * seg_count : 16 + 4 * seg_count])
                id_delta = struct.unpack(f">{seg_count}h", sub[16 + 4 * seg_count : 16 + 6 * seg_count])
                id_range_pos = 16 + 6 * seg_count
                id_range_offset = struct.unpack(f">{seg_count}H", sub[id_range_pos : id_range_pos + 2 * seg_count])
                for s in range(seg_count):
                    if end_code[s] == 0xFFFF:
                        break
                    for u in range(start_code[s], end_code[s] + 1):
                        if id_range_offset[s] == 0:
                            g = (u + id_delta[s]) & 0xFFFF
                        else:
                            roff = id_range_pos + 2 * s + id_range_offset[s] + 2 * (u - start_code[s])
                            if roff + 2 > len(sub):
                                continue
                            g = struct.unpack(">H", sub[roff : roff + 2])[0]
                            if g != 0:
                                g = (g + id_delta[s]) & 0xFFFF
                        if g:
                            u2g[u] = g
    return maxp_ng, c2g, u2g, glyfs


def _parse_tounicode_cmap(tu_str: str) -> dict[int, str]:
    res: dict[int, str] = {}
    for sec in re.findall(r"beginbfchar(.*?)endbfchar", tu_str, re.S):
        for m in re.finditer(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", sec):
            c = int(m.group(1), 16)
            hexu = m.group(2)
            res[c] = "".join(chr(int(hexu[j : j + 4], 16)) for j in range(0, len(hexu), 4))
    for sec in re.findall(r"beginbfrange(.*?)endbfrange", tu_str, re.S):
        for m in re.finditer(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", sec):
            c1, c2 = int(m.group(1), 16), int(m.group(2), 16)
            hexu = m.group(3)
            if len(hexu) == 4:
                u1 = int(hexu, 16)
                for idx in range(c2 - c1 + 1):
                    res[c1 + idx] = chr(u1 + idx)
    return res


class CorpusFontDecoder:
    """Deterministic TrueType GID & glyph-outline decoder built from the local FAPEC PDF corpus."""

    def __init__(self, pdf_paths: list[Path]) -> None:
        self.gid_exact: dict[tuple[str, int], dict[int, str]] = {}
        self.gid_family: dict[str, dict[int, str]] = {}
        self.glyf_map: dict[bytes, str] = {}
        self._build_reference(pdf_paths)

    def _build_reference(self, pdf_paths: list[Path]) -> None:
        for path in pdf_paths:
            if not path.exists():
                continue
            try:
                doc = pymupdf.open(str(path))
            except Exception:
                continue
            seen_xrefs: set[int] = set()
            for pno in range(len(doc)):
                for f in doc.get_page_fonts(pno):
                    xref, ext, _, base, _, _ = f
                    if xref in seen_xrefs or ext != "ttf":
                        continue
                    seen_xrefs.add(xref)
                    fam_root = re.split(r"[,-]", base.split("+")[-1])[0]
                    _, _, _, fbytes = doc.extract_font(xref)
                    ng, c2g, u2g, glyfs = _parse_ttf_tables(fbytes)
                    if ng == 0:
                        continue
                    for u, g in u2g.items():
                        ch = chr(u)
                        self.gid_exact.setdefault((fam_root, ng), {})[g] = ch
                        self.gid_family.setdefault(fam_root, {}).setdefault(g, ch)
                        if g in glyfs and glyfs[g]:
                            self.glyf_map[(fam_root, glyfs[g])] = ch

                    obj = doc.xref_object(xref)
                    m = re.search(r"/ToUnicode\s+(\d+)\s+0\s+R", obj)
                    if m:
                        tu = doc.xref_stream(int(m.group(1))).decode("latin1", errors="ignore")
                        c2u = _parse_tounicode_cmap(tu)
                        for c, u_str in c2u.items():
                            if c in c2g:
                                g = c2g[c]
                                self.gid_exact.setdefault((fam_root, ng), {})[g] = u_str
                                self.gid_family.setdefault(fam_root, {}).setdefault(g, u_str)
                                if g in glyfs and glyfs[g]:
                                    self.glyf_map[(fam_root, glyfs[g])] = u_str
            doc.close()

    def build_doc_font_decoders(self, doc: pymupdf.Document) -> dict[str, dict[int, str]]:
        """
        Return {font_name: {cid: unicode_str}} for fonts lacking ToUnicode & standard Unicode cmap,
        used with TEXT_CID_FOR_UNKNOWN_UNICODE | TEXT_INHIBIT_SPACES | TEXT_PRESERVE_WHITESPACE | TEXT_PRESERVE_LIGATURES.
        """
        decoders: dict[str, dict[int, str]] = {}
        seen_xrefs: set[int] = set()
        for pno in range(len(doc)):
            for f in doc.get_page_fonts(pno):
                xref, ext, _, base, _, _ = f
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                obj = doc.xref_object(xref)
                if "/ToUnicode" in obj:
                    continue
                if ext == "cff" and "Symbol" in base:
                    decoders[base] = {1: "•", 2: "→"}
                    decoders[base.split("+")[-1]] = decoders[base]
                    continue
                if ext != "ttf":
                    continue
                _, _, _, fbytes = doc.extract_font(xref)
                ng, c2g, u2g, glyfs = _parse_ttf_tables(fbytes)
                if u2g or not c2g:
                    continue
                fam_root = re.split(r"[,-]", base.split("+")[-1])[0]
                cid_dec: dict[int, str] = {}
                for c, g in c2g.items():
                    if g == 3:
                        cid_dec[c] = " "
                    elif (fam_root, ng) in self.gid_exact and g in self.gid_exact[(fam_root, ng)]:
                        cid_dec[c] = self.gid_exact[(fam_root, ng)][g]
                    elif g in glyfs and (fam_root, glyfs[g]) in self.glyf_map:
                        cid_dec[c] = self.glyf_map[(fam_root, glyfs[g])]
                    elif fam_root in self.gid_family and g in self.gid_family[fam_root]:
                        cid_dec[c] = self.gid_family[fam_root][g]
                    elif g in STANDARD_VERDANA_FALLBACK_GIDS:
                        cid_dec[c] = STANDARD_VERDANA_FALLBACK_GIDS[g]
                decoders[base] = cid_dec
                decoders[base.split("+")[-1]] = cid_dec
        return decoders
