"""
Sorgu Listesi ve Konfigürasyonu
"""

from .revenue import REVENUE_QUERIES
from .examination import EXAMINATION_QUERIES
from .inventory import INVENTORY_QUERIES

# Tüm sorguların birleştirilmesi
QUERIES = {
    **REVENUE_QUERIES,
    **EXAMINATION_QUERIES,
    **INVENTORY_QUERIES
}
