from .revenue import REVENUE_QUERIES
from .examination import EXAMINATION_QUERIES
from .inventory import INVENTORY_QUERIES

# Aggregate all queries into a single dictionary
QUERIES = {}
QUERIES.update(REVENUE_QUERIES)
QUERIES.update(EXAMINATION_QUERIES)
QUERIES.update(INVENTORY_QUERIES)
