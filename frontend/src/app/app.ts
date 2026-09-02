import { CommonModule, registerLocaleData } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import localeFr from '@angular/common/locales/fr';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { SalesForecastComponent } from './workbook/sales-forecast';
import { SalesDiagnosisComponent } from './workbook/sales-diagnosis';
import { SalesSourcesComponent } from './workbook/sales-sources';
import { WorkbookQualityComponent } from './workbook/workbook-quality';
import { WorkbookMappingComponent } from './workbook/workbook-mapping';
import { AppIcon } from './shared/app-icon';
import {
  AgentApiService,
  AgentExchange,
  TriggeredAlert,
  AlertRuleRecord,
  ChartType,
  ComparisonResult,
  ConversationSession,
  ExcelFileInfo,
  FileOverview,
  RiskClientResult,
  RiskResult,
  SharedReport,
  SimulationResult,
  SalesSource,
} from './services/agent-api.service';

registerLocaleData(localeFr);

type Section = 'analyse' | 'overview' | 'diagnosis' | 'forecast' | 'comparison' | 'files' | 'quality' | 'risks' | 'alerts' | 'reports';
type DisplayChartType = 'barres' | 'ligne' | 'camembert';

interface NavigationItem {
  id: Section;
  label: string;
  icon: string;
}

interface ExcelFile {
  id: string;
  name: string;
  size: string;
  rows: number | string;
  period: string;
  importedAt: string;
  status: 'Prêt' | 'À vérifier';
}

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  time: string;
  tool?: string;
  rawData?: unknown;
  sources?: SalesSource[];
  warnings?: string[];
  suggestions?: string[];
  chartType?: DisplayChartType;
  chartTitle?: string;
  chartData?: ChartDatum[];
}

interface RiskClient {
  client: string;
  score: number;
  level: 'Élevé' | 'Moyen' | 'Faible' | 'Nouveau';
  revenueDrop: number;
  orderDrop: number;
  inactiveDays: number;
  reason: string;
}

interface AlertRule {
  id: string;
  threshold: number;
  metric: string;
  condition: string;
  scope: string;
  enabled: boolean;
  lastCheck: string;
}

interface AlertNotification extends TriggeredAlert {
  id: string;
  fileName: string;
}

interface ChartDatum {
  label: string;
  value: number;
  percentage: number;
  height: number;
  color: string;
}

interface ReportExchange extends AgentExchange {
  chartType?: DisplayChartType;
  chartTitle?: string;
  chartData?: ChartDatum[];
}

interface ComparisonMonthRow {
  firstMonth: string;
  secondMonth: string;
  firstRevenue: number;
  secondRevenue: number;
  difference: number;
  variation: number;
  firstHeight: number;
  secondHeight: number;
}

@Component({
  selector: 'app-root',
  imports: [CommonModule, FormsModule, AppIcon, WorkbookMappingComponent, WorkbookQualityComponent, SalesSourcesComponent, SalesDiagnosisComponent, SalesForecastComponent],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App implements OnInit {
  private readonly api = inject(AgentApiService);
  private readonly chartColors = [
    'var(--brand)',
    'var(--blue)',
    'var(--amber)',
    'var(--text-muted)',
    'var(--red)',
    'var(--text-secondary)',
  ];

  readonly navigation: NavigationItem[] = [
    { id: 'analyse', label: 'Analyse', icon: 'MessageSquareText' },
    { id: 'overview', label: 'Vue d’ensemble', icon: 'LayoutDashboard' },
    { id: 'diagnosis', label: 'Diagnostic', icon: 'ChartNoAxesColumn' },
    { id: 'forecast', label: 'Prévisions', icon: 'ChartLine' },
    { id: 'comparison', label: 'Comparaison', icon: 'ChartNoAxesColumn' },
    { id: 'files', label: 'Fichiers', icon: 'Files' },
    { id: 'quality', label: 'Qualité des données', icon: 'FileSpreadsheet' },
    { id: 'risks', label: 'Clients à risque', icon: 'ShieldAlert' },
    { id: 'alerts', label: 'Alertes', icon: 'BellRing' },
    { id: 'reports', label: 'Rapports', icon: 'FileChartColumn' },
  ];

  readonly activeSection = signal<Section>('analyse');
  readonly theme = signal<'light' | 'dark'>(this.initialTheme());
  readonly mobileMenuOpen = signal(false);
  readonly connectionState = signal<'checking' | 'online' | 'offline'>('checking');
  readonly groqConfigured = signal(false);
  readonly files = signal<ExcelFile[]>([]);
  readonly selectedFileId = signal('');
  readonly sessions = signal<ConversationSession[]>([]);
  readonly currentSessionId = signal<string | null>(null);
  readonly messages = signal<ChatMessage[]>([]);
  readonly activeSource = signal<SalesSource | null>(null);
  readonly overview = signal<FileOverview | null>(null);
  readonly comparison = signal<ComparisonResult | null>(null);
  readonly comparisonFirstFileId = signal('');
  readonly comparisonSecondFileId = signal('');
  readonly isComparing = signal(false);
  readonly simulation = signal<SimulationResult | null>(null);
  readonly riskResult = signal<RiskResult | null>(null);
  readonly riskClients = signal<RiskClient[]>([]);
  readonly alertRules = signal<AlertRule[]>([]);
  readonly alertNotifications = signal<AlertNotification[]>([]);
  readonly reports = signal<SharedReport[]>([]);
  readonly sharedReportMode = signal(false);
  readonly publicReport = signal<SharedReport | null>(null);
  readonly chartType = signal<DisplayChartType>('barres');
  readonly chartData = signal<ChartDatum[]>([]);
  readonly chartTitle = signal('Dernières données analysées');
  readonly isThinking = signal(false);
  readonly isUploading = signal(false);
  readonly isLoadingRisks = signal(false);
  readonly shareLink = signal('');
  readonly apiError = signal('');
  readonly toast = signal('');

  question = '';
  riskThreshold = 30;
  riskLimit = 10;
  alertThreshold = 10;
  alertMetric = 'Chiffre d’affaires mensuel';
  fileSearch = '';
  riskScope: 'all' | 'active' = 'all';

  readonly selectedFile = computed(() =>
    this.files().find((file) => file.id === this.selectedFileId()),
  );

  readonly comparisonFirstFile = computed(() =>
    this.files().find((file) => file.id === this.comparisonFirstFileId()),
  );

  readonly comparisonSecondFile = computed(() =>
    this.files().find((file) => file.id === this.comparisonSecondFileId()),
  );

  readonly comparisonMonthlyRows = computed<ComparisonMonthRow[]>(() => {
    const result = this.comparison();
    if (!result) return [];
    const first = result.evolution_fichier_1 ?? [];
    const second = result.evolution_fichier_2 ?? [];
    const length = Math.max(first.length, second.length);
    const maximum = Math.max(
      ...first.map((item) => item.chiffre_affaires),
      ...second.map((item) => item.chiffre_affaires),
      1,
    );

    return Array.from({ length }, (_, index) => {
      const firstItem = first[index];
      const secondItem = second[index];
      const firstRevenue = firstItem?.chiffre_affaires ?? 0;
      const secondRevenue = secondItem?.chiffre_affaires ?? 0;
      const difference = secondRevenue - firstRevenue;
      return {
        firstMonth: firstItem?.mois ?? '—',
        secondMonth: secondItem?.mois ?? '—',
        firstRevenue,
        secondRevenue,
        difference,
        variation: firstRevenue ? Math.round((difference / firstRevenue) * 10000) / 100 : 0,
        firstHeight: firstRevenue ? Math.max(5, Math.round((firstRevenue / maximum) * 100)) : 0,
        secondHeight: secondRevenue ? Math.max(5, Math.round((secondRevenue / maximum) * 100)) : 0,
      };
    });
  });

  readonly comparisonVerdict = computed(() => {
    const result = this.comparison();
    if (!result) return '';
    const variation = Math.abs(result.variation_pourcentage);
    if (result.variation_pourcentage > 0) {
      return `Le deuxième fichier progresse de ${variation} % par rapport au fichier de référence.`;
    }
    if (result.variation_pourcentage < 0) {
      return `Le deuxième fichier recule de ${variation} % par rapport au fichier de référence.`;
    }
    return 'Le chiffre d’affaires est identique dans les deux fichiers.';
  });

  readonly filteredRiskClients = computed(() =>
    this.riskClients()
      .filter((client) => client.score >= this.riskThreshold)
      .slice(0, this.riskLimit),
  );

  readonly pageTitle = computed(() => {
    const item = this.navigation.find((navigation) => navigation.id === this.activeSection());
    return item?.label ?? 'Analyse';
  });

  readonly connectionLabel = computed(() => {
    if (this.connectionState() === 'online') return 'API connectée';
    if (this.connectionState() === 'offline') return 'API indisponible';
    return 'Connexion en cours';
  });

  readonly overviewChartData = computed(() =>
    this.createChartData(
      (this.overview()?.monthly_revenue ?? []).map((item) => ({
        label: item.mois,
        value: item.chiffre_affaires,
      })),
    ),
  );
  readonly overviewLinePoints = computed(() => this.buildLinePoints(this.overviewChartData(), 610, 165));
  readonly overviewAreaPoints = computed(() => this.buildAreaPoints(this.overviewChartData(), 610, 165));

  readonly publicMonthlyChartData = computed(() =>
    this.createChartData(
      (this.publicReport()?.overview?.monthly_revenue ?? []).map((item) => ({
        label: item.mois,
        value: item.chiffre_affaires,
      })),
    ),
  );

  readonly publicTopClientChartData = computed(() =>
    this.createChartData(
      (this.publicReport()?.overview?.top_clients ?? []).slice(0, 6).map((item) => ({
        label: item.client,
        value: item.chiffre_affaires,
      })),
    ),
  );

  readonly publicDisplayedChartData = computed(() =>
    this.createChartData(this.publicReport()?.displayed_chart?.data ?? []),
  );

  readonly publicDisplayedChartType = computed<DisplayChartType>(() => {
    const type = this.publicReport()?.displayed_chart?.chart_type;
    return type === 'ligne' || type === 'camembert' ? type : 'barres';
  });

  readonly publicMonthlyLinePoints = computed(() => this.buildLinePoints(this.publicMonthlyChartData()));
  readonly publicMonthlyLineAreaPoints = computed(() => this.buildAreaPoints(this.publicMonthlyChartData()));
  readonly publicLinePoints = computed(() => this.buildLinePoints(this.publicDisplayedChartData()));
  readonly publicLineAreaPoints = computed(() => this.buildAreaPoints(this.publicDisplayedChartData()));
  readonly publicPieGradient = computed(() => this.buildPieGradient(this.publicDisplayedChartData()));

  readonly publicConversationExchanges = computed<ReportExchange[]>(() =>
    [...(this.publicReport()?.exchanges ?? [])].reverse().map((exchange) => {
      const chartType = this.normalizeChartType(exchange.graphique);
      const chartRows = this.extractChartRows(exchange.donnees_brutes);
      return {
        ...exchange,
        chartType,
        chartTitle: chartType && chartRows.length
          ? this.inferChartTitle(exchange.donnees_brutes)
          : undefined,
        chartData: chartType && chartRows.length
          ? this.createChartData(chartRows)
          : undefined,
      };
    }),
  );

  constructor() {
    this.applyTheme(this.theme());
  }

  ngOnInit(): void {
    const reportMatch = window.location.pathname.match(/^\/shared\/([^/]+)$/);
    if (reportMatch) {
      this.sharedReportMode.set(true);
      this.loadPublicReport(decodeURIComponent(reportMatch[1]));
      return;
    }
    this.checkHealth();
    this.refreshFiles();
    this.loadAlerts();
    this.loadReports();
  }

  setSection(section: Section): void {
    this.activeSection.set(section);
    this.mobileMenuOpen.set(false);
    if (section === 'risks') this.loadRisks();
    if (section === 'comparison') this.loadComparison();
    if (section === 'alerts') this.loadAlerts();
    if (section === 'reports') this.loadReports(this.selectedFile()?.name);
  }

  refreshActiveFile(): void {
    const file = this.selectedFile();
    if (!file) return;
    this.loadOverview(file.name);
    this.loadRisks();
    this.loadComparison();
    this.showToast('Données actualisées');
  }

  toggleTheme(): void {
    const nextTheme = this.theme() === 'light' ? 'dark' : 'light';
    this.theme.set(nextTheme);
    this.applyTheme(nextTheme);
    localStorage.setItem('excel-agent-theme', nextTheme);
  }

  selectFile(fileId: string): void {
    const file = this.files().find((item) => item.id === fileId);
    if (!file || fileId === this.selectedFileId()) return;
    this.selectedFileId.set(fileId);
    this.loadFileWorkspace(file.name);
    this.showToast('Fichier actif mis à jour');
  }

  selectSession(sessionId: string): void {
    const session = this.sessions().find((item) => item.session_id === sessionId);
    if (session) this.applySession(session);
  }

  selectComparisonFirst(fileId: string): void {
    this.comparisonFirstFileId.set(fileId);
    this.comparison.set(null);
  }

  selectComparisonSecond(fileId: string): void {
    this.comparisonSecondFileId.set(fileId);
    this.comparison.set(null);
  }

  runComparison(showFeedback = true): void {
    const first = this.comparisonFirstFile();
    const second = this.comparisonSecondFile();
    if (!first || !second || first.id === second.id || this.isComparing()) return;

    const firstId = first.id;
    const secondId = second.id;
    this.isComparing.set(true);
    this.apiError.set('');
    this.api.compareFiles(first.name, second.name).subscribe({
      next: ({ result }) => {
        if (this.comparisonFirstFileId() === firstId && this.comparisonSecondFileId() === secondId) {
          this.comparison.set(result);
          if (showFeedback) this.showToast('Comparaison actualisée');
        }
        this.isComparing.set(false);
      },
      error: (error) => {
        this.isComparing.set(false);
        this.comparison.set(null);
        this.handleApiError(error, 'Comparaison impossible.');
      },
    });
  }

  startNewSession(): void {
    if (!this.selectedFile()) return;
    this.currentSessionId.set(null);
    this.messages.set([]);
    this.shareLink.set('');
    this.applyOverviewChart();
    this.showToast('Nouvelle session prête');
  }

  sendQuestion(suggestedQuestion?: string): void {
    const content = (suggestedQuestion ?? this.question).trim();
    const file = this.selectedFile();
    if (!content || !file || this.isThinking()) return;

    this.apiError.set('');
    this.messages.update((messages) => [
      ...messages,
      { id: crypto.randomUUID(), role: 'user', content, time: this.currentTime() },
    ]);
    this.question = '';
    this.isThinking.set(true);

    this.api.askQuestion({
      file_name: file.name,
      question: content,
      session_id: this.currentSessionId() ?? undefined,
      risk_file_names: this.files().map((item) => item.name),
    }).subscribe({
      next: (response) => {
        this.currentSessionId.set(response.session_id);
        const assistant = this.exchangeToAssistant(response.exchange, this.currentTime());
        this.messages.update((messages) => [...messages, assistant]);
        this.updateChartFromExchange(response.exchange);
        this.updateSimulationFromExchange(response.exchange);
        this.isThinking.set(false);
        this.refreshSessionList(file.name);
      },
      error: (error) => {
        this.isThinking.set(false);
        this.handleApiError(error, 'Impossible d’obtenir une réponse de l’agent.');
      },
    });
  }

  handleQuestionKeydown(event: KeyboardEvent): void {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      this.sendQuestion();
    }
  }

  handleFiles(event: Event): void {
    const input = event.target as HTMLInputElement;
    const selectedFiles = Array.from(input.files ?? []);
    if (!selectedFiles.length || this.isUploading()) return;

    this.isUploading.set(true);
    this.apiError.set('');
    this.api.uploadFiles(selectedFiles).subscribe({
      next: (results) => {
        this.isUploading.set(false);
        input.value = '';
        const saved = results.filter((result) => result.status === 'saved');
        const duplicates = results.filter((result) => result.status === 'duplicate');
        const errors = results.filter((result) => result.status === 'error');
        const notifications = saved.flatMap((result) =>
          (result.alert_evaluation?.alerts ?? []).map((alert) => ({
            ...alert,
            id: crypto.randomUUID(),
            fileName: result.alert_evaluation?.file_name ?? result.file?.name ?? result.original_name,
          })),
        );
        if (notifications.length) {
          this.alertNotifications.update((current) =>
            [...notifications, ...current].slice(0, 20),
          );
        }
        const preferredName = saved[0]?.file?.name ?? duplicates[0]?.file?.name;
        this.refreshFiles(preferredName);
        const parts = [
          saved.length ? `${saved.length} ajouté(s)` : '',
          duplicates.length ? `${duplicates.length} doublon(s) ignoré(s)` : '',
          errors.length ? `${errors.length} erreur(s)` : '',
        ].filter(Boolean);
        if (notifications.length) {
          parts.push(`${notifications.length} alerte(s) détectée(s)`);
        }
        this.showToast(parts.join(' · ') || 'Import terminé');
        if (errors.length) this.apiError.set(errors.map((item) => item.error).filter(Boolean).join(' '));
      },
      error: (error) => {
        this.isUploading.set(false);
        input.value = '';
        this.handleApiError(error, 'Import impossible.');
      },
    });
  }

  removeFile(fileId: string): void {
    const file = this.files().find((item) => item.id === fileId);
    if (!file || !window.confirm(`Retirer ${file.name} de la bibliothèque ?`)) return;

    this.api.deleteFile(file.name).subscribe({
      next: () => {
        this.showToast('Fichier retiré de la bibliothèque');
        this.refreshFiles();
      },
      error: (error) => this.handleApiError(error, 'Suppression impossible.'),
    });
  }

  loadRisks(): void {
    const activeName = this.selectedFile()?.name;
    const fileNames = this.riskScope === 'active' && activeName
      ? [activeName]
      : this.files().map((file) => file.name);
    if (!fileNames.length || this.isLoadingRisks()) return;
    this.isLoadingRisks.set(true);
    this.api.analyzeRisks(fileNames, this.riskThreshold, this.riskLimit).subscribe({
      next: ({ result }) => {
        this.riskResult.set(result);
        this.riskClients.set(result.clients.map((client) => this.mapRiskClient(client)));
        this.isLoadingRisks.set(false);
      },
      error: (error) => {
        this.isLoadingRisks.set(false);
        this.handleApiError(error, 'Analyse des risques impossible.');
      },
    });
  }

  toggleAlert(ruleId: string): void {
    const rule = this.alertRules().find((item) => item.id === ruleId);
    if (!rule) return;

    if (rule.enabled) {
      this.api.deleteAlert(rule.id).subscribe({
        next: () => this.alertRules.update((rules) =>
          rules.map((item) => item.id === rule.id ? { ...item, enabled: false } : item),
        ),
        error: (error) => this.handleApiError(error, 'Modification de l’alerte impossible.'),
      });
      return;
    }

    this.api.createAlert(rule.threshold).subscribe({
      next: (record) => this.alertRules.set([this.mapAlert(record)]),
      error: (error) => this.handleApiError(error, 'Modification de l’alerte impossible.'),
    });
  }

  addAlert(): void {
    this.api.createAlert(this.alertThreshold).subscribe({
      next: (record) => {
        this.alertRules.set([this.mapAlert(record)]);
        this.showToast('Règle enregistrée');
      },
      error: (error) => this.handleApiError(error, 'Enregistrement de l’alerte impossible.'),
    });
  }

  dismissAlertNotification(notificationId: string): void {
    this.alertNotifications.update((notifications) =>
      notifications.filter((notification) => notification.id !== notificationId),
    );
  }

  dismissAllAlertNotifications(): void {
    this.alertNotifications.set([]);
  }

  formatAlertMonth(value: string): string {
    const date = new Date(`${value}-01T00:00:00`);
    if (Number.isNaN(date.getTime())) return value;
    return new Intl.DateTimeFormat('fr-FR', {
      month: 'long',
      year: 'numeric',
    }).format(date);
  }

  generateShareLink(): void {
    const file = this.selectedFile();
    const sessionId = this.currentSessionId();
    const session = this.sessions().find((item) => item.session_id === sessionId);
    if (!file) return;

    const displayedChart = this.chartData().length
      ? {
          chart_type: this.chartType(),
          title: this.chartTitle(),
          data: this.chartData().map(({ label, value }) => ({ label, value })),
        }
      : undefined;

    this.api.createReport({
      file_name: file.name,
      session_id: sessionId ?? undefined,
      title: session?.title || `Analyse de ${file.name}`,
      validity_days: 30,
      comparison: this.comparison(),
      simulation: this.simulation(),
      alerts: this.alertRules(),
      risk_analysis: this.riskResult(),
      displayed_chart: displayedChart,
    }).subscribe({
      next: (report) => {
        this.shareLink.set(`${window.location.origin}/shared/${report.report_id}`);
        this.reports.update((reports) => [report, ...reports.filter((item) => item.report_id !== report.report_id)]);
        this.showToast('Lien en lecture seule généré');
      },
      error: (error) => this.handleApiError(error, 'Création du rapport impossible.'),
    });
  }

  copyShareLink(): void {
    if (!this.shareLink()) return;
    navigator.clipboard?.writeText(this.shareLink()).then(
      () => this.showToast('Lien copié'),
      () => this.handleApiError(null, 'Copie du lien impossible.'),
    );
  }

  openReport(reportId: string): void {
    window.open(`/shared/${encodeURIComponent(reportId)}`, '_blank', 'noopener,noreferrer');
  }

  riskTone(score: number): 'high' | 'medium' | 'low' {
    if (score >= 60) return 'high';
    if (score >= 30) return 'medium';
    return 'low';
  }

  formatRawData(data: unknown): string {
    if (data === undefined || data === null) return 'Aucune donnée brute';
    return typeof data === 'string' ? data : JSON.stringify(data, null, 2);
  }

  filteredFiles(): ExcelFile[] {
    const search = this.fileSearch.trim().toLocaleLowerCase('fr');
    return search
      ? this.files().filter((file) => file.name.toLocaleLowerCase('fr').includes(search))
      : this.files();
  }

  formatDate(value: string, withTime = false): string {
    const date = new Date(value.replace(' ', 'T'));
    if (Number.isNaN(date.getTime())) return value;
    return new Intl.DateTimeFormat('fr-FR', withTime
      ? { dateStyle: 'medium', timeStyle: 'short' }
      : { dateStyle: 'medium' },
    ).format(date);
  }

  overviewPeriod(): string {
    const months = this.overview()?.monthly_revenue ?? [];
    if (!months.length) return 'Période non disponible';
    return months.length === 1 ? months[0].mois : `${months[0].mois} – ${months.at(-1)?.mois}`;
  }

  private checkHealth(): void {
    this.api.health().subscribe({
      next: (health) => {
        this.connectionState.set(health.status === 'ok' && health.database === 'ok' ? 'online' : 'offline');
        this.groqConfigured.set(health.groq_configured);
      },
      error: () => this.connectionState.set('offline'),
    });
  }

  private refreshFiles(preferredName?: string): void {
    this.api.listFiles().subscribe({
      next: (items) => {
        const files = items.map((item) => this.mapFile(item));
        this.files.set(files);
        if (!files.length) {
          this.clearWorkspace();
          return;
        }

        const next = files.find((file) => file.name === preferredName)
          ?? files.find((file) => file.id === this.selectedFileId())
          ?? files[0];
        const changed = next.id !== this.selectedFileId();
        this.selectedFileId.set(next.id);
        this.ensureComparisonSelection(files);
        if (changed || preferredName || !this.overview()) this.loadFileWorkspace(next.name);
        this.loadComparison();
      },
      error: (error) => this.handleApiError(error, 'Chargement des fichiers impossible.'),
    });
  }

  private loadFileWorkspace(fileName: string): void {
    this.currentSessionId.set(null);
    this.messages.set([]);
    this.shareLink.set('');
    this.loadSessions(fileName);
    this.loadOverview(fileName);
    this.loadRisks();
    this.loadReports(fileName);
  }

  private loadSessions(fileName: string): void {
    this.api.listSessions(fileName).subscribe({
      next: (sessions) => {
        if (this.selectedFile()?.name !== fileName) return;
        this.sessions.set(sessions);
        if (sessions.length) this.applySession(sessions[0]);
      },
      error: (error) => this.handleApiError(error, 'Chargement des sessions impossible.'),
    });
  }

  private refreshSessionList(fileName: string): void {
    this.api.listSessions(fileName).subscribe({
      next: (sessions) => this.sessions.set(sessions),
      error: () => undefined,
    });
  }

  private applySession(session: ConversationSession): void {
    this.currentSessionId.set(session.session_id);
    const time = this.formatTime(session.updated_at);
    const messages: ChatMessage[] = [];
    for (const exchange of [...session.exchanges].reverse()) {
      messages.push({
        id: crypto.randomUUID(),
        role: 'user',
        content: exchange.question,
        time,
      });
      messages.push(this.exchangeToAssistant(exchange, time));
    }
    this.messages.set(messages);

    const chartExchange = session.exchanges.find((exchange) => this.extractChartRows(exchange.donnees_brutes).length);
    if (chartExchange) this.updateChartFromExchange(chartExchange);

    this.simulation.set(null);
    const simulationExchange = session.exchanges.find((exchange) => {
      const tools = Array.isArray(exchange.outil) ? exchange.outil : [exchange.outil];
      return tools.includes('simuler_ca');
    });
    if (simulationExchange) this.updateSimulationFromExchange(simulationExchange);
  }

  private loadOverview(fileName: string): void {
    this.api.getOverview(fileName).subscribe({
      next: ({ result }) => {
        if (this.selectedFile()?.name !== fileName) return;
        this.overview.set(result);
        if (!this.chartData().length) this.applyOverviewChart();
      },
      error: (error) => this.handleApiError(error, 'Résumé du fichier indisponible.'),
    });
  }

  private loadComparison(): void {
    const files = this.files();
    if (files.length < 2) {
      this.comparison.set(null);
      this.comparisonFirstFileId.set('');
      this.comparisonSecondFileId.set('');
      return;
    }
    this.ensureComparisonSelection(files);
    this.runComparison(false);
  }

  private ensureComparisonSelection(files: ExcelFile[]): void {
    if (files.length < 2) return;
    const firstExists = files.some((file) => file.id === this.comparisonFirstFileId());
    const secondExists = files.some((file) => file.id === this.comparisonSecondFileId());
    if (!firstExists) this.comparisonFirstFileId.set(files[1].id);
    if (!secondExists) this.comparisonSecondFileId.set(files[0].id);
    if (this.comparisonFirstFileId() === this.comparisonSecondFileId()) {
      const alternative = files.find((file) => file.id !== this.comparisonFirstFileId());
      this.comparisonSecondFileId.set(alternative?.id ?? '');
    }
  }

  private loadAlerts(): void {
    this.api.listAlerts().subscribe({
      next: (rules) => this.alertRules.set(rules.map((rule) => this.mapAlert(rule))),
      error: (error) => this.handleApiError(error, 'Chargement des alertes impossible.'),
    });
  }

  private loadReports(fileName?: string): void {
    this.api.listReports(fileName).subscribe({
      next: (reports) => this.reports.set(reports),
      error: (error) => this.handleApiError(error, 'Chargement des rapports impossible.'),
    });
  }

  private loadPublicReport(reportId: string): void {
    this.api.getReport(reportId).subscribe({
      next: (report) => this.publicReport.set(report),
      error: (error) => this.handleApiError(error, 'Ce rapport est introuvable ou a expiré.'),
    });
  }

  private mapFile(file: ExcelFileInfo): ExcelFile {
    return {
      id: file.name,
      name: file.name,
      size: this.formatBytes(file.size),
      rows: '—',
      period: 'Détectée à l’analyse',
      importedAt: this.formatDate(file.modified_at, true),
      status: 'Prêt',
    };
  }

  private mapAlert(rule: AlertRuleRecord): AlertRule {
    return {
      id: rule.alert_id,
      threshold: rule.seuil,
      metric: 'Chiffre d’affaires mensuel',
      condition: `Baisse supérieure à ${rule.seuil} %`,
      scope: 'Tous les fichiers',
      enabled: true,
      lastCheck: 'À chaque nouvel import',
    };
  }

  private mapRiskClient(client: RiskClientResult): RiskClient {
    const levels: Record<RiskClientResult['niveau_risque'], RiskClient['level']> = {
      eleve: 'Élevé',
      moyen: 'Moyen',
      faible: 'Faible',
      nouveau: 'Nouveau',
    };
    const reason = client.raisons.length
      ? `${client.raisons.join(' ; ')}.`
      : 'Aucun signal de risque détecté.';
    return {
      client: client.client,
      score: client.score_risque,
      level: levels[client.niveau_risque],
      revenueDrop: client.baisse_ca_pourcentage,
      orderDrop: client.baisse_commandes_pourcentage,
      inactiveDays: client.jours_sans_achat,
      reason: reason.charAt(0).toUpperCase() + reason.slice(1),
    };
  }

  private exchangeToAssistant(exchange: AgentExchange, time: string): ChatMessage {
    const chartType = this.normalizeChartType(exchange.graphique);
    const chartRows = this.extractChartRows(exchange.donnees_brutes);
    return {
      id: crypto.randomUUID(),
      role: 'assistant',
      content: exchange.reponse,
      time,
      tool: Array.isArray(exchange.outil) ? exchange.outil.join(', ') : exchange.outil ?? undefined,
      rawData: exchange.donnees_brutes,
      sources: exchange.sources,
      warnings: exchange.warnings,
      suggestions: exchange.questions_suggerees ?? [],
      chartType,
      chartTitle: chartType && chartRows.length
        ? this.inferChartTitle(exchange.donnees_brutes)
        : undefined,
      chartData: chartType && chartRows.length
        ? this.createChartData(chartRows)
        : undefined,
    };
  }

  messageLinePoints(data: ChartDatum[]): string {
    return this.buildLinePoints(data);
  }

  messageLineAreaPoints(data: ChartDatum[]): string {
    return this.buildAreaPoints(data);
  }

  messagePieGradient(data: ChartDatum[]): string {
    return this.buildPieGradient(data);
  }

  messageChartMinimumWidth(data: ChartDatum[]): number {
    return Math.max(0, data.length * 72);
  }

  private updateChartFromExchange(exchange: AgentExchange): void {
    const rows = this.extractChartRows(exchange.donnees_brutes);
    if (!rows.length) return;
    this.chartData.set(this.createChartData(rows));
    const chartType = this.normalizeChartType(exchange.graphique);
    if (chartType) this.chartType.set(chartType);
    this.chartTitle.set(this.inferChartTitle(exchange.donnees_brutes));
  }

  private updateSimulationFromExchange(exchange: AgentExchange): void {
    const tools = Array.isArray(exchange.outil) ? exchange.outil : [exchange.outil];
    if (!tools.includes('simuler_ca')) return;

    const rawData = exchange.donnees_brutes;
    if (!rawData || typeof rawData !== 'object' || Array.isArray(rawData)) return;
    const record = rawData as Record<string, unknown>;
    const simulation = (
      record['simuler_ca'] && typeof record['simuler_ca'] === 'object'
        ? record['simuler_ca']
        : record
    ) as Partial<SimulationResult>;
    if (typeof simulation.ca_projete !== 'number') return;
    this.simulation.set(simulation as SimulationResult);
  }

  private applyOverviewChart(): void {
    const topClients = this.overview()?.top_clients ?? [];
    if (!topClients.length) {
      this.chartData.set([]);
      return;
    }
    this.chartData.set(this.createChartData(
      topClients.slice(0, 6).map((item) => ({ label: item.client, value: item.chiffre_affaires })),
    ));
    this.chartTitle.set('Chiffre d’affaires par client');
  }

  private extractChartRows(data: unknown): Array<{ label: string; value: number }> {
    let rows: unknown = data;
    if (rows && !Array.isArray(rows) && typeof rows === 'object') {
      const record = rows as Record<string, unknown>;
      rows = record['clients'] ?? record['resultats'] ?? record['donnees'] ?? [];
    }
    if (!Array.isArray(rows)) return [];

    const labelKeys = ['client', 'mois', 'produit', 'date', 'nom', 'label'];
    const valueKeys = [
      'chiffre_affaires',
      'quantite_vendue',
      'score_risque',
      'ca_periode_recente',
      'valeur',
      'value',
    ];

    return rows.flatMap((item) => {
      if (!item || typeof item !== 'object') return [];
      const record = item as Record<string, unknown>;
      const labelKey = labelKeys.find((key) => typeof record[key] === 'string');
      const valueKey = valueKeys.find((key) => typeof record[key] === 'number')
        ?? Object.keys(record).find((key) => typeof record[key] === 'number');
      if (!labelKey || !valueKey) return [];
      return [{ label: String(record[labelKey]), value: Number(record[valueKey]) }];
    });
  }

  private createChartData(rows: Array<{ label: string; value: number }>): ChartDatum[] {
    const total = rows.reduce((sum, item) => sum + Math.max(0, item.value), 0) || 1;
    const maximum = Math.max(...rows.map((item) => item.value), 1);
    return rows.map((item, index) => ({
      ...item,
      percentage: Math.round((Math.max(0, item.value) / total) * 1000) / 10,
      height: Math.max(6, Math.round((Math.max(0, item.value) / maximum) * 92)),
      color: this.chartColors[index % this.chartColors.length],
    }));
  }

  private inferChartTitle(data: unknown): string {
    const rows = Array.isArray(data)
      ? data
      : data && typeof data === 'object'
        ? (data as Record<string, unknown>)['clients']
        : null;
    const first = Array.isArray(rows) ? rows[0] as Record<string, unknown> | undefined : undefined;
    if (first?.['mois']) return 'Évolution mensuelle';
    if (first?.['produit']) return 'Ventes par produit';
    if (first?.['score_risque'] !== undefined) return 'Score de risque par client';
    if (first?.['client']) return 'Chiffre d’affaires par client';
    return 'Dernières données analysées';
  }

  private normalizeChartType(type?: ChartType | null): DisplayChartType | undefined {
    if (type === 'histogramme') return 'barres';
    if (type === 'barres' || type === 'ligne' || type === 'camembert') return type;
    return undefined;
  }

  private buildLinePoints(data: ChartDatum[], width = 310, height = 120): string {
    if (!data.length) return '';
    const maximum = Math.max(...data.map((item) => item.value), 1);
    const startX = 25;
    const top = 15;
    const bottom = height + top;
    const step = data.length > 1 ? width / (data.length - 1) : 0;
    return data.map((item, index) => {
      const x = startX + index * step;
      const y = bottom - (Math.max(0, item.value) / maximum) * height;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
  }

  private buildAreaPoints(data: ChartDatum[], width = 310, height = 120): string {
    const points = this.buildLinePoints(data, width, height);
    if (!points) return '';
    const bottom = height + 25;
    return `25,${bottom} ${points} ${25 + width},${bottom}`;
  }

  private buildPieGradient(data: ChartDatum[]): string {
    if (!data.length) return 'var(--surface-strong)';
    let cursor = 0;
    const segments = data.map((item) => {
      const start = cursor;
      cursor += item.percentage;
      return `${item.color} ${start}% ${cursor}%`;
    });
    return `conic-gradient(${segments.join(', ')})`;
  }

  private clearWorkspace(): void {
    this.selectedFileId.set('');
    this.sessions.set([]);
    this.currentSessionId.set(null);
    this.messages.set([]);
    this.overview.set(null);
    this.comparison.set(null);
    this.comparisonFirstFileId.set('');
    this.comparisonSecondFileId.set('');
    this.simulation.set(null);
    this.riskResult.set(null);
    this.riskClients.set([]);
    this.chartData.set([]);
  }

  private initialTheme(): 'light' | 'dark' {
    const storedTheme = localStorage.getItem('excel-agent-theme');
    if (storedTheme === 'light' || storedTheme === 'dark') return storedTheme;
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  private applyTheme(theme: 'light' | 'dark'): void {
    document.documentElement.dataset['theme'] = theme;
  }

  private handleApiError(error: unknown, fallback: string): void {
    let message = fallback;
    if (error instanceof HttpErrorResponse) {
      const detail = error.error?.detail;
      if (typeof detail === 'string') message = detail;
      else if (error.status === 0) message = 'L’API FastAPI est inaccessible.';
    }
    this.apiError.set(message);
    this.showToast(message);
  }

  private showToast(message: string): void {
    this.toast.set(message);
    window.setTimeout(() => this.toast.set(''), 2600);
  }

  private currentTime(): string {
    return new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit' }).format(new Date());
  }

  private formatTime(value: string): string {
    const date = new Date(value.replace(' ', 'T'));
    if (Number.isNaN(date.getTime())) return '';
    return new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit' }).format(date);
  }

  private formatBytes(bytes: number): string {
    if (bytes < 1024) return `${bytes} o`;
    if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} Ko`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} Mo`;
  }
}
