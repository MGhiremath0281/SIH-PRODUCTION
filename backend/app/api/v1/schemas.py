from pydantic import BaseModel
from typing import List

class CaseIDs(BaseModel):
    case_ids: List[int]
