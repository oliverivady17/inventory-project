# Okos Készletnyilvántartó és Utánpótlás-tervező

Multi-Paradigm Programming Languages – Python Project (Eszterházy Károly Katolikus Egyetem, 2026/2027 1. félév).

## 1. Alkalmazás és architektúra
A rendszer három fő komponensből áll:
- **FastAPI backend (`backend/`)**: REST API, Pydantic validáció, SQLAlchemy ORM és üzleti logika.
- **Streamlit frontend (`frontend/app.py`)**: webes felület diagramokkal, amely kizárólag a FastAPI végpontokat hívja.
- **Karbantartó vezérlő (`maintenance/`)**: aszinkron (`httpx.AsyncClient`) állapotellenőrzés, APScheduler ütemezés és SQLAlchemy alapú backup/visszaállítás.

### Üzleti szabály (Domain-specific rule)
A `backend/rules.py` modul határozza meg egy termék utánpótlási státuszát és javasolt rendelési mennyiségét:
- `reorder_point = ceil(daily_usage * lead_time_days) + safety_stock`
- `CRITICAL`: `quantity <= safety_stock`
- `REORDER`: `safety_stock < quantity <= reorder_point`
- `OK`: `quantity > reorder_point`

### Programozási paradigmák
- **Funkcionális (`backend/rules.py`)**: `calculate_reorder_point`, `calculate_days_of_supply`, `evaluate_replenishment` – tiszta, mellékhatásmentes függvények.
- **Objektumorientált (`backend/services.py`, `maintenance/render_client.py`)**: `InventoryService` és `RenderClient` osztályok.
- **Procedurális (`maintenance/controller.py`, `maintenance/backup.py`)**: lépésekre bontott backup, visszaállítási és ellenőrzési munkafolyamat.

## 2. Telepítés és helyi futtatás
```bash
python -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt