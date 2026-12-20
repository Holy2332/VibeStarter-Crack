#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
squashfs_skills.py - lecteur squashfs 4.0 autonome, lecture seule.

Aucun binaire externe, aucun sudo, aucun telechargement.
Deja present : zlib, lzma (stdlib). zstandard / lz4 seulement si l'image
utilise ces compressions (le script dit quoi installer le cas echeant).

Usage (PowerShell) :
    $S = ".\squashfs_skills.py"
    py $S guest.squashfs --info
    py $S guest.squashfs --find
    py $S guest.squashfs --find skill .claude agents instruction prompt
    py $S guest.squashfs --grep "roblox-ui"
    py $S guest.squashfs --cat "/home/vibe/.claude/skills/roblox-ui/SKILL.md"
    py $S guest.squashfs --list
    py $S guest.squashfs --extract "/home" .\\guest-root
"""
import os
import struct
import sys
import zlib
import lzma

import io

# PowerShell redirige dans un fichier avec l'encodage local (cp1252) : on force
# l'UTF-8 sur la sortie pour qu'un nom de fichier non-latin ne tue pas le dump.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

MAGIC = 0x73717368  # "hsqs"
NO_ENTRY = 0xFFFFFFFFFFFFFFFF
COMP_NAMES = {1: "gzip", 2: "lzma", 3: "lzo", 4: "xz", 5: "lz4", 6: "zstd"}

T_DIR, T_FILE, T_SYM = 1, 2, 3
T_LDIR, T_LREG, T_LSYM = 8, 9, 10

# Superbloc squashfs 4.0, 96 octets :
#   5 x u32   magic, inode_count, mod_time, block_size, frag_count
#   6 x u16   comp_id, block_log, flags, id_count, ver_major, ver_minor
#   8 x u64   root_ref, bytes_used, id_start, xattr_start,
#             inode_start, dir_start, frag_start, export_start
SB_HEAD_FMT = "<IIIIIHHHHHH"   # 5 x u32 + 6 x u16 = 32 octets
SB_TAIL_FMT = "<8Q"            # 8 x u64 = 64 octets
SB_SIZE = 96


class Decompressor:
    """Un seul codec par image, choisi par compression_id du superbloc."""

    def __init__(self, comp_id, block_size):
        self.block_size = block_size
        self.id = comp_id
        self._fn = self._pick(comp_id)

    def _pick(self, cid):
        if cid == 1:
            return zlib.decompress
        if cid == 4:
            return lzma.decompress
        if cid == 2:
            return lambda b: lzma.decompress(b, format=lzma.FORMAT_ALONE)
        if cid == 6:
            return self._zstd()
        if cid == 5:
            return self._lz4()
        raise SystemExit("Compression %s (id %d) non geree." % (COMP_NAMES.get(cid, "?"), cid))

    def _zstd(self):
        try:
            import zstandard as _zstd
            dctx = _zstd.ZstdDecompressor()
            bs = self.block_size
            return lambda b: dctx.decompress(b, max_output_size=bs)
        except ImportError:
            pass
        try:
            from compression import zstd as _z  # Python 3.14+
            return _z.decompress
        except ImportError:
            raise SystemExit(
                "Image compressee en zstd. Deux options, au choix :\n"
                "  A) py -m pip install zstandard\n"
                "  B) installer Python 3.14+ (module compression.zstd natif)\n"
                "Puis relancer la meme commande."
            )

    def _lz4(self):
        try:
            import lz4.block as _lz4
            bs = self.block_size
            return lambda b: _lz4.decompress(b, uncompressed_size=bs)
        except ImportError:
            raise SystemExit("Image compressee en lz4 : py -m pip install lz4, puis relancer.")

    def __call__(self, b):
        return self._fn(b)


class MetaTable:
    """Suite de blocs metadonnees : en-tete 2 octets, bit 0x8000 = non compresse."""

    def __init__(self, img, start, end):
        self.img = img
        self.start = start
        self.blocks = []       # (data_offset, size, uncompressed)
        self.by_ref = {}       # offset relatif au debut de table -> index
        self._plain = {}
        o = start
        while o + 2 <= end:
            hdr = img.data[o] | (img.data[o + 1] << 8)
            size = hdr & 0x7FFF
            if size == 0:
                break
            unc = bool(hdr & 0x8000)
            self.blocks.append((o + 2, size, unc))
            self.by_ref[o - start] = len(self.blocks) - 1
            o += 2 + size

    def plain(self, i):
        v = self._plain.get(i)
        if v is None:
            off, size, unc = self.blocks[i]
            raw = self.img.data[off:off + size]
            v = raw if unc else self.img.decomp(raw)
            self._plain[i] = v
        return v

    def ref_of(self, i):
        return self.blocks[i][0] - 2 - self.start

    def cursor(self, block_ref, off):
        """Curseur qui traverse les blocs sans se soucier des frontieres."""
        idx = self.by_ref.get(block_ref)
        if idx is None:
            raise KeyError("bloc metadonnees inconnu: %#x" % block_ref)
        return MetaCursor(self, idx, off)


class MetaCursor:
    def __init__(self, table, idx, off):
        self.table = table
        self.idx = idx
        self.off = off

    def read(self, n):
        out = bytearray()
        while n > 0 and self.idx < len(self.table.blocks):
            p = self.table.plain(self.idx)
            if self.off >= len(p):
                self.idx += 1
                self.off = 0
                continue
            chunk = p[self.off:self.off + n]
            out += chunk
            n -= len(chunk)
            self.off += len(chunk)
            if self.off >= len(p):
                self.idx += 1
                self.off = 0
        return bytes(out)


class SquashFS:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.data = f.read()
        if len(self.data) < SB_SIZE:
            raise SystemExit("Fichier trop court pour un superbloc squashfs.")
        head = struct.unpack_from(SB_HEAD_FMT, self.data, 0)
        tail = struct.unpack_from(SB_TAIL_FMT, self.data, 32)
        (self.magic, self.inode_count, self.mod_time, self.block_size,
         self.frag_count, self.comp_id, self.block_log, self.flags,
         self.id_count, self.ver_major, self.ver_minor) = head
        (self.root_ref, self.bytes_used, self.id_start, self.xattr_start,
         self.inode_start, self.dir_start, self.frag_start, self.export_start) = tail
        if self.magic != MAGIC:
            raise SystemExit("Pas une image squashfs (magic %#x)." % self.magic)
        if self.ver_major != 4:
            raise SystemExit("squashfs %d.%d non gere." % (self.ver_major, self.ver_minor))
        self.decomp = Decompressor(self.comp_id, self.block_size)
        self.dir_table = MetaTable(self, self.dir_start, self._table_after(self.dir_start))
        self.inode_table = MetaTable(self, self.inode_start, self.dir_start)
        self._frag_cache = {}
        self._ino_map = None

    # -- tables ------------------------------------------------------------
    def _table_after(self, start):
        cands = [self.frag_start, self.export_start, self.id_start, self.xattr_start]
        cands = [c for c in cands if c not in (0, NO_ENTRY) and start < c <= self.bytes_used]
        return min(cands) if cands else self.bytes_used

    def meta_block_at(self, off):
        hdr = self.data[off] | (self.data[off + 1] << 8)
        size = hdr & 0x7FFF
        unc = bool(hdr & 0x8000)
        raw = self.data[off + 2:off + 2 + size]
        return raw if unc else self.decomp(raw)

    # -- inodes ------------------------------------------------------------
    def read_inode(self, ref):
        block = ref >> 16
        off = ref & 0xFFFF
        cur = self.inode_table.cursor(block, off)
        head = cur.read(16)
        if len(head) < 16:
            raise SystemExit("inode tronque a ref %#x" % ref)
        t, mode, uid, gid, mtime, ino = struct.unpack("<HHHHII", head)
        d = {"type": t, "mode": mode, "ino": ino, "mtime": mtime}
        body = 16
        if t == T_DIR:
            start_block, nlink, size, offset, parent = struct.unpack("<IIHHI", cur.read(16))
            body += 16
            d.update(start_block=start_block, size=size, offset=offset, nlink=nlink, parent=parent)
        elif t == T_LDIR:
            nlink, size, start_block, parent, i_count, offset, xattr = struct.unpack(
                "<IIIIHHI", cur.read(24))
            body += 24 + 12 * i_count
            if i_count:
                cur.read(12 * i_count)
            d.update(start_block=start_block, size=size, offset=offset, nlink=nlink, parent=parent)
        elif t in (T_FILE, T_LREG):
            if t == T_FILE:
                blocks_start, frag_idx, block_off, size = struct.unpack("<IIII", cur.read(16))
                body += 16
            else:
                blocks_start, size, sparse, nlink, frag_idx, block_off, xattr = struct.unpack(
                    "<QQQIIII", cur.read(40))
                body += 40
            bs = self.block_size
            n = (size + bs - 1) // bs if frag_idx == 0xFFFFFFFF else size // bs
            raw = cur.read(4 * n) if n else b""
            sizes = list(struct.unpack_from("<%dI" % n, raw, 0)) if n else []
            body += 4 * n
            d.update(blocks_start=blocks_start, frag_idx=frag_idx, block_off=block_off,
                     size=size, sizes=sizes)
        elif t in (T_SYM, T_LSYM):
            nlink, sym_size = struct.unpack("<II", cur.read(8))
            body += 8
            target = cur.read(sym_size)
            body += sym_size
            d.update(target=target.decode("utf-8", "replace"))
        elif t in (4, 5):
            cur.read(8)
            body += 8
        elif t in (6, 7):
            cur.read(4)
            body += 4
        else:
            raise SystemExit("Type d'inode %d inconnu (ref %#x)." % (t, ref))
        d["length"] = body
        return d

    def inode_map(self):
        if self._ino_map is not None:
            return self._ino_map
        m = {}
        if self.export_start not in (0, NO_ENTRY) and self.export_start < self.bytes_used:
            try:
                raw = self.data[self.export_start:self.export_start + 8 * self.inode_count]
                for k in range(len(raw) // 8):
                    m[k + 1] = struct.unpack_from("<Q", raw, k * 8)[0]
            except Exception:
                m = {}
        if not m:
            m = self._walk_inode_table()
        self._ino_map = m
        return m

    def _walk_inode_table(self):
        m = {}
        tbl = self.inode_table
        i, off = 0, 0
        guard = 0
        while i < len(tbl.blocks) and guard < self.inode_count * 2 + 16:
            guard += 1
            p = tbl.plain(i)
            if off >= len(p):
                i += 1
                off = 0
                continue
            ref = (tbl.ref_of(i) << 16) | off
            try:
                node = self.read_inode(ref)
            except Exception as e:
                sys.stderr.write("walk inode: %s\n" % e)
                break
            m[node["ino"]] = ref
            end = off + node["length"]
            if end >= len(p):
                i += 1
                off = end - len(p)
            else:
                off = end
        return m

    # -- directories -------------------------------------------------------
    def read_dir(self, node):
        cur = self.dir_table.cursor(node["start_block"], node["offset"])
        buf = cur.read(node["size"] + 3)
        p = 0
        entries = []
        while p + 12 <= len(buf):
            count, start_blk, base = struct.unpack_from("<III", buf, p)
            p += 12
            for _ in range(count + 1):
                if p + 8 > len(buf):
                    p = len(buf)
                    break
                e_off, delta, etype, name_size = struct.unpack_from("<HhHH", buf, p)
                p += 8
                name = buf[p:p + name_size + 1].decode("utf-8", "replace")
                p += name_size + 1
                entries.append({
                    "name": name,
                    "type": etype,
                    "ino": (base + delta) & 0xFFFFFFFF,
                    "ref": (start_blk << 16) | e_off,
                })
        return entries

    def walk(self, ref=None, prefix="", depth=0):
        ref = self.root_ref if ref is None else ref
        node = self.read_inode(ref)
        yield (prefix or "/"), node
        if node["type"] in (T_DIR, T_LDIR) and depth < 64:
            for e in self.read_dir(node):
                path = prefix + "/" + e["name"]
                if e["type"] in (T_DIR, T_LDIR):
                    for item in self.walk(e["ref"], path, depth + 1):
                        yield item
                else:
                    try:
                        child = self.read_inode(e["ref"])
                    except Exception:
                        continue
                    yield path, child

    # -- file data ---------------------------------------------------------
    def resolve(self, path):
        """Chemin absolu -> (node, ref). Marche dossier par dossier."""
        parts = [x for x in path.strip("/").split("/") if x]
        ref = self.root_ref
        node = self.read_inode(ref)
        for part in parts:
            if node["type"] not in (T_DIR, T_LDIR):
                return None, None
            nxt = None
            for e in self.read_dir(node):
                if e["name"] == part:
                    nxt = e
                    break
            if nxt is None:
                return None, None
            ref = nxt["ref"]
            node = self.read_inode(ref)
        return node, ref

    def list_bounded(self, ref_or_path, max_depth=2, prefix=""):
        """Parcours borne en profondeur : indispensable sur 13 000 inodes."""
        if isinstance(ref_or_path, str):
            ref = None
            base = ref_or_path.rstrip("/") or "/"
        else:
            ref, base = ref_or_path, prefix
        node = self.read_inode(self.root_ref if ref is None else ref)
        shown = 0
        kind = "d" if node["type"] in (T_DIR, T_LDIR) else "f"
        print("%s %8s  %s" % (kind, human(node.get("size", 0)), base or "/"))
        shown += 1
        if node["type"] not in (T_DIR, T_LDIR) or max_depth <= 0:
            return shown
        try:
            entries = self.read_dir(node)
        except Exception as e:
            print("  !! read_dir: %s" % e)
            return shown
        for e in entries:
            path = (base.rstrip("/") if base != "/" else "") + "/" + e["name"]
            if e["type"] in (T_DIR, T_LDIR):
                shown += self.list_bounded(e["ref"], max_depth - 1, path)
            else:
                try:
                    child = self.read_inode(e["ref"])
                    sz = child.get("size", 0)
                except Exception:
                    sz = 0
                k = "d" if e["type"] in (T_DIR, T_LDIR) else "f"
                print("%s %8s  %s" % (k, human(sz), path))
                shown += 1
        return shown

    def fragment_plain(self, idx):
        v = self._frag_cache.get(idx)
        if v is None:
            if self.frag_start in (0, NO_ENTRY):
                raise SystemExit("Fragment %d demande mais pas de table de fragments." % idx)
            per = self.block_size // 16
            bi, slot = divmod(idx, per)
            ptr = struct.unpack_from("<Q", self.data, self.frag_start + bi * 8)[0]
            plain = self.meta_block_at(ptr)
            start_block, size_raw, _unused = struct.unpack_from("<QII", plain, slot * 16)
            n = size_raw & 0xFFFFFF
            unc = bool(size_raw & 0x1000000)
            raw = self.data[start_block:start_block + n]
            v = raw if unc else self.decomp(raw)
            self._frag_cache[idx] = v
        return v

    def read_file(self, node):
        size = node["size"]
        out = bytearray()
        bs = self.block_size
        cur = node["blocks_start"]
        for s in node.get("sizes", []):
            n = s & 0xFFFFFF
            unc = bool(s & 0x1000000)
            if n == 0:
                out += b"\0" * bs
                continue
            raw = self.data[cur:cur + n]
            cur += n
            out += raw if unc else self.decomp(raw)
        tail = size - len(out)
        if tail > 0 and node.get("frag_idx", 0xFFFFFFFF) != 0xFFFFFFFF:
            frag = self.fragment_plain(node["frag_idx"])
            o = node["block_off"]
            out += frag[o:o + tail]
        return bytes(out[:size])


# ---------------------------------------------------------------------------
def human(n):
    for unit in ("o", "Ko", "Mo", "Go"):
        if n < 1024 or unit == "Go":
            return "%.1f %s" % (n, unit) if unit != "o" else "%d o" % n
        n /= 1024.0
    return "%d o" % n


def print_info(img):
    print("squashfs %d.%d  magic ok" % (img.ver_major, img.ver_minor))
    print("  compression   : %s (id %d)" % (COMP_NAMES.get(img.comp_id, "?"), img.comp_id))
    print("  block_size    : %d (%s)" % (img.block_size, human(img.block_size)))
    print("  inodes        : %d" % img.inode_count)
    print("  fragments     : %d" % img.frag_count)
    print("  octets utilises: %d (%s)" % (img.bytes_used, human(img.bytes_used)))
    print("  table inodes  : %#x" % img.inode_start)
    print("  table dirs    : %#x" % img.dir_start)
    print("  table frags   : %#x" % img.frag_start)
    print("  table export  : %#x" % img.export_start)
    print("  root inode ref: %#x" % img.root_ref)
    print("  dirs meta     : %d blocs / inodes meta : %d blocs"
          % (len(img.dir_table.blocks), len(img.inode_table.blocks)))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    path = sys.argv[1]
    rest = sys.argv[2:]
    img = SquashFS(path)

    mode_info = False
    mode_list = False
    list_depth = None
    ls_path = None
    find_pats = None
    grep_pat = None
    grep_under = None
    cat_path = None
    extract_prefix = None
    extract_dest = None

    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--info":
            mode_info = True
            i += 1
        elif a == "--list":
            mode_list = True
            i += 1
        elif a == "--ls":
            ls_path = rest[i + 1]
            i += 2
        elif a == "--depth":
            try:
                list_depth = int(rest[i + 1])
            except Exception:
                list_depth = None
            i += 2
        elif a == "--find":
            i += 1
            pats = []
            while i < len(rest) and not rest[i].startswith("--"):
                pats.append(rest[i])
                i += 1
            find_pats = pats or ["skill", ".claude", "agents", "instructions", "prompt"]
        elif a == "--grep":
            grep_pat = rest[i + 1]
            i += 2
        elif a == "--under":
            grep_under = rest[i + 1].rstrip("/")
            i += 2
        elif a == "--cat":
            cat_path = rest[i + 1]
            i += 2
        elif a == "--extract":
            extract_prefix = rest[i + 1]
            extract_dest = rest[i + 2]
            i += 3
        else:
            i += 1

    if not (mode_info or mode_list or ls_path or find_pats or grep_pat or cat_path or extract_prefix):
        mode_info = True
        find_pats = ["skill", ".claude", "agents", "instructions"]

    if ls_path:
        want = ls_path.rstrip("/") or "/"
        node, ref = img.resolve(want)
        if node is None:
            raise SystemExit("dossier introuvable : %s" % ls_path)
        print("== %s ==" % want)
        if node["type"] not in (T_DIR, T_LDIR):
            print("  (pas un dossier)")
            return
        for e in img.read_dir(node):
            try:
                child = img.read_inode(e["ref"])
                sz = child.get("size", 0) if e["type"] in (T_FILE, T_LREG) else 0
                link = (" -> " + child.get("target", "")) if e["type"] in (T_SYM, T_LSYM) else ""
            except Exception:
                sz, link = 0, ""
            kind = "d" if e["type"] in (T_DIR, T_LDIR) else ("l" if link else "f")
            print("  %s %8s  %s%s" % (kind, human(sz), e["name"], link))
        return

    if mode_list and list_depth is not None:
        shown = img.list_bounded("/", list_depth)
        print("\n%d entrees." % shown)
        return

    if mode_info:
        print_info(img)
        print()

    if cat_path:
        target = cat_path.rstrip("/")
        if target.lower().startswith("/guest-root/"):
            target = target[len("/guest-root"):]
        node, _ref = img.resolve(target)
        if node is None:
            raise SystemExit("chemin introuvable : %s" % target)
        if node["type"] in (T_SYM, T_LSYM):
            print("lien -> %s" % node.get("target", ""))
            return
        if node["type"] not in (T_FILE, T_LREG):
            raise SystemExit("pas un fichier : %s" % target)
        sys.stdout.write(img.read_file(node).decode("utf-8", "replace"))
        return

    if extract_prefix:
        pref = extract_prefix.rstrip("/")
        count = 0
        for p, node in img.walk():
            if not p.startswith(pref):
                continue
            rel = p[len(pref):].lstrip("/")
            if not rel:
                continue
            dest = os.path.join(extract_dest, rel)
            if node["type"] in (T_DIR, T_LDIR):
                os.makedirs(dest, exist_ok=True)
            elif node["type"] in (T_FILE, T_LREG):
                os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
                with open(dest, "wb") as f:
                    f.write(img.read_file(node))
                count += 1
        print("extrait %d fichiers vers %s" % (count, extract_dest))
        return

    hits = 0
    for p, node in img.walk():
        if grep_under and not p.startswith(grep_under):
            continue
        if mode_list:
            kind = "d" if node["type"] in (T_DIR, T_LDIR) else "f"
            print("%s %8s  %s" % (kind, human(node.get("size", 0)), p))
            hits += 1
        if find_pats and any(pat.lower() in p.lower() for pat in find_pats):
            kind = "dir " if node["type"] in (T_DIR, T_LDIR) else "file"
            print("%s %8s  %s" % (kind, human(node.get("size", 0)), p))
            hits += 1
        if grep_pat and node["type"] in (T_FILE, T_LREG) and node.get("size", 0) < 2_000_000:
            try:
                txt = img.read_file(node).decode("utf-8", "replace")
            except Exception:
                continue
            if grep_pat.lower() in txt.lower():
                print("MATCH %s (%s)" % (p, human(node["size"])))
                hits += 1
    print("\n%d resultat(s)." % hits)


if __name__ == "__main__":
    main()

