from typing import Literal
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from logistics_sim import simulate_intralogistics_flow
from kaizen_agent import LeanKaizenCopilot
from database import init_db, save_simulation_run, get_operational_kpis

app = FastAPI(
    title="Lean Intralogistics & Digital Twin API",
    description="Simulador de Fluxo Produtivo, Takt Time, Frota AGV/Mizusumashi, KPIs SQL e Copiloto Kaizen (PT/EN/ES).",
    version="1.1.0",
)

init_db()
copilot = LeanKaizenCopilot()

class SimulationRequest(BaseModel):
    line_name: str = Field(default="Linha Estampagem & Solda robotizada 01", description="Nome da linha produtiva")
    shift_available_seconds: int = Field(default=28800, gt=0, description="Tempo disponível no turno em segundos (ex: 8h = 28800s)")
    customer_demand_units: int = Field(default=640, gt=0, description="Demanda do cliente no turno (peças)")
    avg_cycle_time_seconds: float = Field(default=41.5, gt=0, description="Tempo de ciclo atual do posto gargalo (segundos)")
    changeover_smed_seconds: int = Field(default=1200, ge=0, description="Tempo de setup/troca de ferramenta (SMED) em segundos")
    route_distance_meters: float = Field(default=180.0, gt=0, description="Distância só de ida entre almoxarifado e bordo de linha (m)")
    agv_speed_mps: float = Field(default=1.2, gt=0, description="Velocidade média do AGV / AMR / Mizusumashi (m/s)")
    agv_load_unload_seconds: int = Field(default=90, ge=0, description="Tempo total de carga e descarga dos contêineres (segundos)")
    container_capacity_units: int = Field(default=20, gt=0, description="Quantidade de peças por contêiner/embalagem padrão")
    lineside_max_containers: int = Field(default=2, gt=0, description="Capacidade máxima de contêineres no bordo de linha")
    language: Literal["PT", "EN", "ES"] = Field(default="PT", description="Idioma do relatório Kaizen (PT, EN ou ES)")

@app.get("/")
def health_check():
    return {"status": "online", "service": "Lean Intralogistics & Digital Twin API", "dashboard_url": "/painel"}

@app.get("/painel", include_in_schema=False)
def serve_visual_dashboard():
    return FileResponse("painel.html")

@app.post("/simulate/intralogistics")
def run_intralogistics_simulation(req: SimulationRequest):
    sim_result = simulate_intralogistics_flow(
        line_name=req.line_name,
        shift_available_seconds=req.shift_available_seconds,
        customer_demand_units=req.customer_demand_units,
        avg_cycle_time_seconds=req.avg_cycle_time_seconds,
        changeover_smed_seconds=req.changeover_smed_seconds,
        route_distance_meters=req.route_distance_meters,
        agv_speed_mps=req.agv_speed_mps,
        agv_load_unload_seconds=req.agv_load_unload_seconds,
        container_capacity_units=req.container_capacity_units,
        lineside_max_containers=req.lineside_max_containers,
    )
    kaizen_output = copilot.generate_kaizen_plan(sim_result, language=req.language)
    run_id = save_simulation_run(sim_result, kaizen_output["kaizen_plan"]["root_cause_diagnosis"])

    return {
        "simulation_id": run_id,
        "execution_mode": kaizen_output["execution_mode"],
        "engineering_metrics": sim_result,
        "kaizen_and_business_case": kaizen_output["kaizen_plan"],
    }

@app.get("/analytics/kpis")
def fetch_sql_kpis():
    return get_operational_kpis()