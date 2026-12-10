"""Registro dos módulos de domínio da plataforma.

IMPORTANTE: Sempre que criar um novo módulo com modelos SQLAlchemy (`models.py`),
importe os modelos aqui para que `init_db()` (e migrations com Alembic)
consigam enxergar todas as tabelas automaticamente.
"""

from app.modules.alerts.models import Alert, AuditLog  # noqa: F401
from app.modules.documents.models import Document  # noqa: F401
from app.modules.equipments.models import Equipment, SafetySystem  # noqa: F401
from app.modules.items.models import Item  # noqa: F401
from app.modules.maintenance.models import (  # noqa: F401
    EquipmentMaintenancePlan,
    MaintenanceOperation,
)
from app.modules.organizations.models import (  # noqa: F401
    Building,
    Entity,
    ExternalCompany,
    Floor,
    Zone,
)
from app.modules.safety_records.models import (  # noqa: F401
    Anomaly,
    EquipmentDocument,
    MaintenanceIntervention,
    SafetyRecord,
    SafetyRecordDocument,
    SafetyRecordLink,
)
from app.modules.users.models import User  # noqa: F401
