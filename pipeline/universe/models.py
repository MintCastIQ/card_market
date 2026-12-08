# models.py
from dataclasses import dataclass
from typing import List, Optional, Dict, Any


# ---------- Core metadata ----------

@dataclass
class Metadata:
    year: Optional[int] = None
    manufacturer: Optional[str] = None
    set_name: Optional[str] = None
    game: Optional[str] = None
    card_type: Optional[str] = None


# ---------- Raw rows from preprocessor ----------

@dataclass
class CardRow:
    row_index: int
    raw: str
    subset_name: Optional[str] = None
    parallel_list: Optional[List[str]] = None


@dataclass
class SubsetDefinition:
    subset_name: str
    parallel_list: List[str]
    card_rows: List[CardRow]


@dataclass
class PreprocessedChecklist:
    metadata: Metadata
    subsets: List[SubsetDefinition]


# ---------- Chunking ----------

@dataclass
class Chunk:
    metadata: Metadata
    subset_name: str
    parallel_list: List[str]
    card_rows: List[CardRow]


# ---------- Final card representation ----------

@dataclass
class Card:
    num: Optional[int] = None
    player: Optional[str] = None
    team: Optional[str] = None
    serial: Optional[str] = None
    parallel: Optional[str] = None
    notes: Optional[str] = None
    subset_name: Optional[str] = None
    year: Optional[int] = None
    manufacturer: Optional[str] = None
    set_name: Optional[str] = None
    game: Optional[str] = None
    card_type: Optional[str] = None


# ---------- Transform result (JSON + SQL) ----------

@dataclass
class TransformResult:
    json_payload: Dict[str, Any]
    sql_payload: str
