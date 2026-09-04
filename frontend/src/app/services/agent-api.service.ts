import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type ChartType = 'barres' | 'ligne' | 'camembert' | 'histogramme';

export interface WorkbookJoin { sheet: string; sales_key: string; lookup_key: string; label: string }
export interface WorkbookMapping { sheet: string; columns: Record<string, string>; joins: Record<string, WorkbookJoin> }
export interface WorkbookStructure { sheets: { name: string; columns: string[] }[]; mapping: WorkbookMapping; confirmed: boolean }

export interface QualityIssue {
  code: string; field: string | null; column: string | null; count: number;
  rows: number[]; severity: string; impact: string;
}
export interface WorkbookQuality {
  sheet: string; row_count: number; issues: QualityIssue[]; missing_columns: string[]; offset: number; limit: number;
}

export interface ApiHealth {
  status: string;
  database: string;
  groq_configured: boolean;
}

export interface ExcelFileInfo {
  name: string;
  size: number;
  modified_at: string;
}

export interface UploadResult {
  status: 'saved' | 'duplicate' | 'error';
  original_name: string;
  file?: ExcelFileInfo;
  error?: string;
  alert_evaluation?: AlertEvaluation | null;
}

export interface TriggeredAlert {
  type: 'baisse_ca_mensuel';
  seuil: number;
  mois_precedent: string;
  mois_actuel: string;
  ca_precedent: number;
  ca_actuel: number;
  baisse_pourcentage: number;
}

export interface AlertEvaluation {
  file_name: string;
  alerts: TriggeredAlert[];
  error: string | null;
}

export interface SalesSource { file_name: string; revision: string; title: string; amount?: number | null; filters: Record<string, string | boolean | null> }
export interface SalesSourcePage {
  sheet: string; columns: Record<string, string>; column_letters: Record<string, string>;
  filters: SalesSource['filters']; formula: string;
  total: number; count: number; offset: number; limit: number;
  rows: { row: number; amount: number; date: string | null; client: string | null; product: string | null }[];
}

export interface SalesContribution {
  label: string | null; previous: number; current: number; change: number;
  status: 'new' | 'lost' | 'active'; sources: SalesSource[];
}
export interface SalesDiagnosis {
  months: string[]; previous_month: string; current_month: string; previous: number; current: number;
  change: number; percent: number | null; previous_transactions: number; current_transactions: number;
  previous_basket: number; current_basket: number; clients: SalesContribution[]; products: SalesContribution[];
  warnings: string[]; sources: SalesSource[];
}

export interface ForecastPoint { month: string; amount: number }
export interface SalesForecast {
  model: string; seasonal: boolean; confidence: number; warnings: string[];
  metrics: Record<string, { mae: number; rmse: number; count: number }>;
  history: ForecastPoint[];
  forecast: (ForecastPoint & { lower: number | null; upper: number | null; residual_count: number })[];
}

export interface AgentExchange {
  question: string;
  sources?: SalesSource[];
  warnings?: string[];
  outil?: string | string[] | null;
  donnees_brutes?: unknown;
  reponse: string;
  questions_suggerees?: string[];
  graphique?: ChartType | null;
}

export interface ConversationSession {
  session_id: string;
  file_name: string;
  title: string;
  created_at: string;
  updated_at: string;
  exchanges: AgentExchange[];
}

export interface QuestionRequest {
  file_name: string;
  question: string;
  session_id?: string;
  risk_file_names?: string[];
}

export interface QuestionResponse {
  session_id: string;
  file_name: string;
  exchange: AgentExchange;
}

export interface MonthlyRevenue {
  mois: string;
  chiffre_affaires: number;
}

export interface ClientRevenue {
  client: string;
  chiffre_affaires: number;
}

export interface FileOverview {
  sources?: SalesSource[];
  warnings?: string[];
  total_revenue: number;
  row_count: number;
  active_clients: number;
  monthly_revenue: MonthlyRevenue[];
  top_clients: ClientRevenue[];
}

export interface ComparisonResult {
  chiffre_affaires_fichier_1: number;
  chiffre_affaires_fichier_2: number;
  difference: number;
  variation_pourcentage: number;
  evolution_fichier_1: MonthlyRevenue[];
  evolution_fichier_2: MonthlyRevenue[];
}

export interface SimulationResult {
  ca_actuel: number;
  variation_prix: number;
  variation_quantite: number;
  ca_projete: number;
  difference: number;
  variation_totale: number;
}

export interface RiskClientResult {
  client: string;
  score_risque: number;
  niveau_risque: 'eleve' | 'moyen' | 'faible' | 'nouveau';
  baisse_ca_pourcentage: number;
  baisse_commandes_pourcentage: number;
  jours_sans_achat: number;
  raisons: string[];
}

export interface RiskResult {
  periode_precedente: string;
  periode_recente: string;
  nombre_fichiers: number;
  nombre_clients: number;
  resume: Record<'eleve' | 'moyen' | 'faible' | 'nouveau', number>;
  clients: RiskClientResult[];
}

export interface AlertRuleRecord {
  alert_id: string;
  type: 'baisse_ca_mensuel';
  seuil: number;
}

export interface SharedChart {
  chart_type: ChartType;
  title: string;
  data: Array<{ label: string; value: number }>;
}

export interface SharedReportCreateRequest {
  file_name: string;
  session_id?: string;
  title?: string;
  validity_days?: number;
  comparison?: ComparisonResult | null;
  simulation?: SimulationResult | null;
  alerts?: unknown;
  risk_analysis?: RiskResult | null;
  displayed_chart?: SharedChart;
}

export interface SharedReport {
  report_id: string;
  title: string;
  file_name: string;
  active: boolean;
  created_at: string;
  expires_at: string;
  overview?: FileOverview | null;
  exchanges: AgentExchange[];
  comparison?: ComparisonResult | null;
  simulation?: SimulationResult | null;
  alerts?: unknown;
  risk_analysis?: RiskResult | null;
  displayed_chart?: SharedChart | null;
}

@Injectable({ providedIn: 'root' })
export class AgentApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = '/api/v1';

  workbookStructure(file: string): Observable<WorkbookStructure> {
    return this.http.get<WorkbookStructure>(`${this.baseUrl}/files/${encodeURIComponent(file)}/structure`);
  }

  suggestWorkbookMapping(file: string): Observable<{ mapping: WorkbookMapping }> {
    return this.http.post<{ mapping: WorkbookMapping }>(`${this.baseUrl}/files/${encodeURIComponent(file)}/suggest-mapping`, {});
  }

  saveWorkbookMapping(file: string, mapping: WorkbookMapping): Observable<unknown> {
    return this.http.put(`${this.baseUrl}/files/${encodeURIComponent(file)}/mapping`, mapping);
  }

  workbookQuality(file: string, offset: number): Observable<WorkbookQuality> {
    return this.http.get<WorkbookQuality>(`${this.baseUrl}/files/${encodeURIComponent(file)}/quality`, { params: { offset } });
  }

  salesSource(source: SalesSource, offset: number): Observable<SalesSourcePage> {
    return this.http.post<SalesSourcePage>(`${this.baseUrl}/analysis/sources`, { ...source, offset });
  }

  salesDiagnosis(file: string, previous: string, current: string): Observable<{ result: SalesDiagnosis }> {
    return this.http.post<{ result: SalesDiagnosis }>(`${this.baseUrl}/analysis/diagnosis`, {
      file_name: file, previous_month: previous || null, current_month: current || null,
    });
  }

  salesForecast(file: string): Observable<{ result: SalesForecast }> {
    return this.http.post<{ result: SalesForecast }>(`${this.baseUrl}/analysis/forecast`, { file_name: file });
  }

  health(): Observable<ApiHealth> {
    return this.http.get<ApiHealth>(`${this.baseUrl}/health`);
  }

  listFiles(): Observable<ExcelFileInfo[]> {
    return this.http.get<ExcelFileInfo[]>(`${this.baseUrl}/files`);
  }

  uploadFiles(files: File[]): Observable<UploadResult[]> {
    const form = new FormData();
    for (const file of files) {
      form.append('files', file, file.name);
    }
    return this.http.post<UploadResult[]>(`${this.baseUrl}/files`, form);
  }

  deleteFile(fileName: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/files/${encodeURIComponent(fileName)}`);
  }

  listSessions(fileName: string): Observable<ConversationSession[]> {
    return this.http.get<ConversationSession[]>(
      `${this.baseUrl}/files/${encodeURIComponent(fileName)}/sessions`,
    );
  }

  askQuestion(request: QuestionRequest): Observable<QuestionResponse> {
    return this.http.post<QuestionResponse>(`${this.baseUrl}/questions`, request);
  }

  getOverview(fileName: string): Observable<{ result: FileOverview }> {
    const params = new HttpParams().set('file_name', fileName);
    return this.http.get<{ result: FileOverview }>(`${this.baseUrl}/analysis/overview`, { params });
  }

  compareFiles(firstFileName: string, secondFileName: string): Observable<{ result: ComparisonResult }> {
    return this.http.post<{ result: ComparisonResult }>(`${this.baseUrl}/analysis/comparison`, {
      first_file_name: firstFileName,
      second_file_name: secondFileName,
    });
  }

  analyzeRisks(
    fileNames: string[],
    minimumScore: number,
    limit: number,
  ): Observable<{ result: RiskResult }> {
    return this.http.post<{ result: RiskResult }>(`${this.baseUrl}/analysis/risks`, {
      file_names: fileNames,
      minimum_score: minimumScore,
      limit,
    });
  }

  listAlerts(): Observable<AlertRuleRecord[]> {
    return this.http.get<AlertRuleRecord[]>(`${this.baseUrl}/alerts`);
  }

  createAlert(threshold: number): Observable<AlertRuleRecord> {
    return this.http.post<AlertRuleRecord>(`${this.baseUrl}/alerts`, {
      type: 'baisse_ca_mensuel',
      threshold,
    });
  }

  deleteAlert(alertId: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/alerts/${encodeURIComponent(alertId)}`);
  }

  listReports(fileName?: string): Observable<SharedReport[]> {
    const params = fileName ? new HttpParams().set('file_name', fileName) : undefined;
    return this.http.get<SharedReport[]>(`${this.baseUrl}/reports`, { params });
  }

  createReport(request: SharedReportCreateRequest): Observable<SharedReport> {
    return this.http.post<SharedReport>(`${this.baseUrl}/reports`, request);
  }

  getReport(reportId: string): Observable<SharedReport> {
    return this.http.get<SharedReport>(`${this.baseUrl}/reports/${encodeURIComponent(reportId)}`);
  }
}
