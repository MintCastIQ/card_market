import psycopg
import pytest

from pipeline.config import CONFIG
from pipeline.universe.db_writer import ChecklistDBWriter


@pytest.mark.integration
def test_db_writer_inserts_canonical_catalog_and_dedupes_by_hash(sample_metadata):
    writer = ChecklistDBWriter()
    raw_text = "Stars of MLB\nParallels: Base, Gold Border /2023\nSMLB-TEST-1 Juan Soto - NYM"
    payload = {
        "metadata": sample_metadata.to_dict(),
        "subsets": [
            {
                "subset_name": "Stars of MLB",
                "parallels": [
                    {"parallel_name": "Base", "serial_numbered": False},
                    {
                        "parallel_name": "Gold Border /2023",
                        "serial_numbered": True,
                        "serial_max": 2023,
                        "print_run": 2023,
                        "exclusive_to": "Hobby",
                    },
                ],
            }
        ],
        "cards": [
            {
                "card_number": "SMLB-TEST-1",
                "card_name": "Juan Soto",
                "subset": "Stars of MLB",
                "team": "New York Mets",
                "position": "OF",
                "rookie_card": False,
                "rarity": None,
                "language": "English",
            }
        ],
    }
    content_hash = writer.compute_content_hash(raw_text, payload["metadata"])

    try:
        assert writer.is_already_ingested(content_hash) is False
        counts = writer.write_checklist(payload, content_hash=content_hash)

        # "Base" parallel was filtered out; only "Gold Border" inserted
        assert counts == {"sets": 1, "parallels": 1, "cards": 1}
        assert writer.is_already_ingested(content_hash) is True

        with psycopg.connect(CONFIG.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                    "SELECT mintcastiq_set_name FROM public.v_sets WHERE subset = 'Stars of MLB' AND manufacturer_set = %s",
                    (sample_metadata.manufacturer_set,),
                )
            assert cur.fetchone()[0] == "2025 Panini Select Stars of MLB (Baseball)"

            cur.execute(
                    """
                    SELECT sp.parallel_name, sp.serial_max
                    FROM public.set_parallels sp
                    JOIN public.sets s ON s.id = sp.set_id
                    WHERE s.subset = 'Stars of MLB' AND s.manufacturer_set = %s
                    """,
                    (sample_metadata.manufacturer_set,),
                )
            assert cur.fetchall() == [("Gold Border", 2023)]
    finally:
        with psycopg.connect(CONFIG.database_url) as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute(
                "DELETE FROM public.checklist_ingestions WHERE content_hash = %s",
                (content_hash,),
            )
            cur.execute(
                "DELETE FROM public.sets WHERE manufacturer_set = %s",
                (sample_metadata.manufacturer_set,),
            )
