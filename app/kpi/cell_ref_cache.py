"""Process-local cache for unambiguous radio identities from ``cell_ref``.

The reference table is global, so the radio tuple is a sufficient cache key.
Each lookup also observes the latest completed reference import generation;
this makes a worker-completed import invalidate every API process on its next
read without relying on process-local notifications.
"""
from __future__ import annotations

from threading import Lock

from sqlalchemy import text


_lock = Lock()
_generation: tuple | None | object = object()
_unique_candidates: dict[tuple[int, int, int], dict | None] = {}


def invalidate_cell_reference_cache() -> None:
    """Discard every cached positive and negative candidate."""
    global _generation
    with _lock:
        _unique_candidates.clear()
        _generation = object()


def _reference_generation(db) -> tuple | None:
    row = db.execute(text("""
        SELECT id,rows_loaded,rows_rejected,snapshot_date
        FROM reference_import
        WHERE status IN ('completed','empty')
        ORDER BY uploaded_at DESC,id DESC LIMIT 1
    """)).mappings().first()
    if row is None:
        return None
    return (
        row['id'], int(row['rows_loaded']), int(row['rows_rejected']),
        row['snapshot_date'],
    )


def unique_cell_references(db, wanted) -> dict[tuple[int, int, int], dict]:
    """Resolve only unique ``(system, ARFCN, PCI)`` candidates.

    Missing and ambiguous tuples are cached as ``None`` as deliberately as
    successful matches: both must remain null and neither merits another full
    reference-table lookup until the reference generation changes.
    """
    global _generation
    keys = sorted({(int(system), int(arfcn), int(pci)) for system, arfcn, pci in wanted})
    if not keys:
        return {}
    generation = _reference_generation(db)
    with _lock:
        if generation != _generation:
            _unique_candidates.clear()
            _generation = generation
        missing = [key for key in keys if key not in _unique_candidates]
        if missing:
            # Keep the lock across the cold lookup. Radio Snapshot requests run
            # concurrently; without this, they all pay for the same scan.
            candidates = db.execute(text("""
                WITH wanted AS (
                  SELECT * FROM unnest(
                    CAST(:systems AS smallint[]),CAST(:arfcns AS integer[]),
                    CAST(:pcis AS integer[])
                  ) AS w(system,arfcn,pci)
                ), matching AS (
                  SELECT w.system,w.arfcn,w.pci,r.id,r.source_cellule,r.site_name,r.sector
                  FROM wanted w JOIN cell_ref r
                    ON w.system=7 AND r.earfcn=w.arfcn AND r.pci=w.pci
                  UNION ALL
                  SELECT w.system,w.arfcn,w.pci,r.id,r.source_cellule,r.site_name,r.sector
                  FROM wanted w JOIN cell_ref r
                    ON w.system=9 AND r.nr_arfcn=w.arfcn AND r.pci=w.pci
                )
                SELECT system,arfcn,pci,MIN(source_cellule) AS source_cellule,
                       MIN(site_name) AS site_name,
                       MIN(sector) AS sector,COUNT(*)::int AS candidate_count
                FROM matching GROUP BY system,arfcn,pci
                HAVING COUNT(*)=1
                ORDER BY system,arfcn,pci
            """), {
                'systems': [item[0] for item in missing],
                'arfcns': [item[1] for item in missing],
                'pcis': [item[2] for item in missing],
            }).mappings()
            resolved = {
                (int(item['system']), int(item['arfcn']), int(item['pci'])): dict(item)
                for item in candidates
            }
            for key in missing:
                _unique_candidates[key] = resolved.get(key)
        return {
            key: value for key in keys
            if (value := _unique_candidates.get(key)) is not None
        }
