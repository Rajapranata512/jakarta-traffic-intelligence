from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple, Union

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str


class SummaryResponse(BaseModel):
    rows: int
    roads: int
    directions: int
    date_start: str
    date_end: str
    coord_missing: List[str]


class RoadListResponse(BaseModel):
    roads: List[str]
    count: int


class SnapshotTopCongestion(BaseModel):
    road_name: str
    congestion_score: float
    status: str


class SnapshotSummaryModel(BaseModel):
    total_roads: int
    mapped_roads: int
    total_vehicle: float
    mean_speed: float
    status_counts: Dict[str, int]
    top_congestion: SnapshotTopCongestion


class SnapshotRowModel(BaseModel):
    road_name: str
    vehicle_total: Optional[float] = None
    vol_smp: Optional[float] = None
    avg_speed: Optional[float] = None
    congestion_score: Optional[float] = None
    status: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    provider: Optional[str] = None
    provider_name: Optional[str] = None
    free_flow_speed: Optional[float] = None
    snapshot_provider: Optional[str] = None
    snapshot_id: Optional[int] = None
    fetched_at: Optional[str] = None


class SnapshotCompactResponse(BaseModel):
    snapshot_time: str
    direction: str
    source: str
    provider: Optional[str] = None
    live_snapshot_id: Optional[int] = None
    summary: SnapshotSummaryModel
    rows: List[SnapshotRowModel]


class EDAQualityMetricModel(BaseModel):
    metric: str
    value: Union[int, float, str]


class EDACityTrendPointModel(BaseModel):
    datetime: Optional[str] = None
    vehicle_total: Optional[float] = None
    vol_smp: Optional[float] = None
    avg_speed: Optional[float] = None


class EDACorrelationCellModel(BaseModel):
    x: str
    y: str
    value: float


class EDAWeekdayHourCellModel(BaseModel):
    weekday: str
    hour: int
    value: Optional[float] = None


class EDAHourlyDistributionRowModel(BaseModel):
    hour: int
    count: int
    min: Optional[float] = None
    q1: Optional[float] = None
    median: Optional[float] = None
    q3: Optional[float] = None
    max: Optional[float] = None
    mean: Optional[float] = None


class EDADescriptiveRowModel(BaseModel):
    metric: str
    count: Optional[float] = None
    mean: Optional[float] = None
    std: Optional[float] = None
    min: Optional[float] = None
    q25: Optional[float] = None
    median: Optional[float] = None
    q75: Optional[float] = None
    max: Optional[float] = None


class EDASelectedSeriesModel(BaseModel):
    road_name: str
    direction: str
    target: str
    points: int


class EDACompactResponse(BaseModel):
    dataset: SummaryResponse
    quality_metrics: List[EDAQualityMetricModel]
    citywide_trend: List[EDACityTrendPointModel]
    correlation: List[EDACorrelationCellModel]
    selected_series: EDASelectedSeriesModel
    weekday_hour: List[EDAWeekdayHourCellModel]
    hourly_distribution: List[EDAHourlyDistributionRowModel]
    descriptive_stats: List[EDADescriptiveRowModel]
    notes: List[str] = Field(default_factory=list)


class SeriesRowModel(BaseModel):
    datetime: Optional[str] = None
    vehicle_total: Optional[float] = None
    vol_smp: Optional[float] = None
    avg_speed: Optional[float] = None


class RoadSeriesResponse(BaseModel):
    road_name: str
    direction: str
    rows: List[SeriesRowModel]


class MetricsModel(BaseModel):
    mae: float
    mse: float
    rmse: float
    mape: float


class DiagnosticsModel(BaseModel):
    adf_pvalue: Optional[float] = None
    ljungbox_pvalue: Optional[float] = None


class ActualPointModel(BaseModel):
    datetime: Optional[str] = None
    actual: float


class HoldoutPointModel(BaseModel):
    datetime: Optional[str] = None
    actual: float
    predicted: float


class ForecastPointModel(BaseModel):
    datetime: Optional[str] = None
    forecast: float
    ci_lower: float
    ci_upper: float


class ForecastSummaryModel(BaseModel):
    horizon: int
    mean_forecast: float
    peak_forecast: float


class RoadStudyCompactResponse(BaseModel):
    road_name: str
    direction: str
    target: str
    order: List[int]
    train_size: int
    test_size: int
    metrics: MetricsModel
    diagnostics: DiagnosticsModel
    latest_actual: ActualPointModel
    recent_actuals: List[ActualPointModel]
    holdout_tail: List[HoldoutPointModel]
    forecast: List[ForecastPointModel]
    forecast_summary: ForecastSummaryModel


class RoadMetricRowModel(BaseModel):
    road_name: str
    direction: str
    target: str
    observations: int
    train_size: int
    test_size: int
    order_text: str
    latest_datetime: Optional[str] = None
    latest_actual: Optional[float] = None
    forecast_mean: Optional[float] = None
    forecast_peak: Optional[float] = None
    mae: Optional[float] = None
    mse: Optional[float] = None
    rmse: Optional[float] = None
    mape: Optional[float] = None
    adf_pvalue: Optional[float] = None
    ljungbox_pvalue: Optional[float] = None
    stationary_flag: Optional[bool] = None
    residual_ok_flag: Optional[bool] = None
    forecast_quality: Optional[str] = None
    rmse_rank: Optional[int] = None
    mae_rank: Optional[int] = None
    mape_rank: Optional[int] = None
    composite_score: Optional[float] = None
    composite_rank: Optional[int] = None
    error_message: Optional[str] = None


class RoadMetricExportResponse(BaseModel):
    generated_at: str
    direction: str
    target: str
    road_count: int
    valid_models: int
    error_count: int
    rows: List[RoadMetricRowModel]
    top_5: List[RoadMetricRowModel]


class RoadMetricExportGenerationResponse(BaseModel):
    generated_at: str
    direction: str
    target: str
    csv_path: str
    json_path: str
    top_csv_path: str
    summary_md_path: str
    rows: int
    valid_models: int
    error_count: int


class LiveProviderStatusResponse(BaseModel):
    default_provider: str
    providers: Dict[str, bool]
    cache_ttl_seconds: int
    timeout_seconds: int


class LiveFlowItemModel(BaseModel):
    item_id: str
    provider: str
    provider_name: Optional[str] = None
    matched_road_name: Optional[str] = None
    match_distance_m: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    live_speed: Optional[float] = None
    free_flow_speed: Optional[float] = None
    live_score: Optional[float] = None
    live_status: Optional[str] = None
    color: Optional[str] = None
    confidence: Optional[Any] = None
    geometry: List[Tuple[float, float]] = Field(default_factory=list)


class LiveIncidentItemModel(BaseModel):
    item_id: str
    provider: str
    matched_road_name: Optional[str] = None
    match_distance_m: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: Optional[str] = None
    incident_type: Optional[Any] = None
    geometry: List[Tuple[float, float]] = Field(default_factory=list)


class LiveRoadMatchItemModel(BaseModel):
    matched_road_name: str
    provider: str
    provider_name: Optional[str] = None
    live_speed: Optional[float] = None
    free_flow_speed: Optional[float] = None
    live_score: Optional[float] = None
    live_status: Optional[str] = None
    color: Optional[str] = None
    confidence: Optional[Any] = None


class LiveOverlayResponse(BaseModel):
    provider: str
    available: bool
    error: Optional[str] = None
    warnings: List[str]
    fetched_at: Optional[str] = None
    flow_items: List[LiveFlowItemModel]
    incident_items: List[LiveIncidentItemModel]
    road_matches: List[LiveRoadMatchItemModel]
    meta: Dict[str, Any]


class LiveHistorySummaryResponse(BaseModel):
    db_path: str
    provider: str
    total_snapshots: int
    snapshots_last_window: int
    window_hours: int
    latest_snapshot_id: Optional[int] = None
    latest_fetched_at: Optional[str] = None
    latest_provider: Optional[str] = None
    latest_available: Optional[bool] = None
    latest_flow_count: int
    latest_incident_count: int
    latest_road_match_count: int
    latest_error: Optional[str] = None


class LiveHistorySnapshotRowModel(BaseModel):
    matched_road_name: str
    provider: Optional[str] = None
    provider_name: Optional[str] = None
    live_speed: Optional[float] = None
    free_flow_speed: Optional[float] = None
    live_score: Optional[float] = None
    live_status: Optional[str] = None
    color: Optional[str] = None
    fetched_at: Optional[str] = None
    snapshot_id: Optional[int] = None
    snapshot_provider: Optional[str] = None


class LiveHistoryLatestResponse(BaseModel):
    provider: str
    rows: List[LiveHistorySnapshotRowModel]
    count: int


class LiveRoadHistoryPointModel(BaseModel):
    fetched_at: Optional[str] = None
    snapshot_provider: Optional[str] = None
    provider: Optional[str] = None
    provider_name: Optional[str] = None
    live_speed: Optional[float] = None
    free_flow_speed: Optional[float] = None
    live_score: Optional[float] = None
    live_status: Optional[str] = None
    color: Optional[str] = None


class LiveRoadHistoryResponse(BaseModel):
    road_name: str
    provider: str
    hours: int
    count: int
    rows: List[LiveRoadHistoryPointModel]


class LiveRecentSnapshotRowModel(BaseModel):
    snapshot_id: Optional[int] = None
    fetched_at: Optional[str] = None
    provider: Optional[str] = None
    available: Optional[bool] = None
    flow_count: Optional[int] = None
    incident_count: Optional[int] = None
    road_match_count: Optional[int] = None
    error_text: Optional[str] = None


class LiveSchedulerTaskStatusModel(BaseModel):
    available: bool
    exists: bool
    task_name: str
    state: Optional[str] = None
    last_run_time: Optional[str] = None
    next_run_time: Optional[str] = None
    last_task_result: Optional[int] = None
    repetition_interval: Optional[str] = None
    start_boundary: Optional[str] = None
    execute: Optional[str] = None
    arguments: Optional[str] = None
    error: Optional[str] = None


class LiveHistoryMonitorResponse(BaseModel):
    checked_at: str
    task: LiveSchedulerTaskStatusModel
    history_summary: LiveHistorySummaryResponse
    recent_snapshots: List[LiveRecentSnapshotRowModel]
    log_path: str
    log_tail: List[str]
