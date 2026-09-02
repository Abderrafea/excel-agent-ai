import { CommonModule } from '@angular/common';
import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { AgentApiService, SalesForecast } from '../services/agent-api.service';

@Component({
  selector: 'app-sales-forecast',
  imports: [CommonModule],
  template: `
    <section class="workbook-panel">
      <h3>Prévisions des ventes</h3>
      @if (result(); as data) {
        <p>Modèle sélectionné · <strong>{{ names[data.model] }}</strong>
          @if (data.seasonal) { · saisonnalité annuelle }
        </p>
        @for (warning of data.warnings; track warning) { <p>{{ warning }}</p> }
        <div class="table-scroll">
          <svg viewBox="0 0 640 225" class="analysis-chart" role="img" aria-label="Historique et prévision des ventes">
            <line x1="25" x2="615" [attr.y1]="chart().zero" [attr.y2]="chart().zero" stroke="currentColor" opacity=".3"/>
            @if (chart().band) { <polygon [attr.points]="chart().band" fill="var(--blue)" opacity=".18"/> }
            <polyline [attr.points]="chart().history" fill="none" stroke="currentColor" stroke-width="2"/>
            <polyline [attr.points]="chart().future" fill="none" stroke="var(--blue)" stroke-width="3" stroke-dasharray="6 4"/>
            <text x="25" y="215" fill="currentColor" font-size="12">{{ data.history[0].month }}</text>
            <text x="615" y="215" text-anchor="end" fill="currentColor" font-size="12">{{ data.forecast[2].month }}</text>
          </svg>
        </div>
        <p>Trait plein · historique. Trait pointillé · prévision.</p>
        <div class="table-scroll"><table>
          <thead><tr><th>Mois</th><th>Chiffre d’affaires prévu</th><th>Intervalle empirique à {{ data.confidence | percent }}</th></tr></thead>
          <tbody>@for (item of data.forecast; track item.month) {
            <tr><td>{{ item.month }}</td><td>{{ item.amount | number:'1.2-2':'fr' }} DH</td>
              <td>@if (item.lower !== null && item.upper !== null) {
                {{ item.lower | number:'1.2-2':'fr' }} à {{ item.upper | number:'1.2-2':'fr' }} DH
              } @else { Historique de validation insuffisant }</td></tr>
          }</tbody>
        </table></div>
        <h4>Erreurs mesurées sur les mois passés</h4>
        <div class="table-scroll"><table>
          <thead><tr><th>Modèle</th><th>MAE</th><th>RMSE</th><th>Prévisions évaluées</th></tr></thead>
          <tbody>@for (model of data.metrics | keyvalue; track model.key) {
            <tr><td>{{ names[model.key] }}</td><td>{{ model.value.mae | number:'1.2-2':'fr' }} DH</td>
              <td>{{ model.value.rmse | number:'1.2-2':'fr' }} DH</td><td>{{ model.value.count }}</td></tr>
          }</tbody>
        </table></div>
      } @else { <p role="status">{{ error() || 'Calcul des prévisions…' }}</p> }
    </section>
  `,
  styleUrl: './workbook.scss',
})
export class SalesForecastComponent {
  private readonly api = inject(AgentApiService);
  readonly file = input.required<string>();
  readonly result = signal<SalesForecast | null>(null);
  readonly error = signal('');
  readonly names: Record<string, string> = { naive: 'Dernier mois', holt_winters: 'Lissage exponentiel' };
  readonly chart = computed(() => {
    const data = this.result();
    if (!data) return { zero: 190, band: '', history: '', future: '' };
    const points = [...data.history, ...data.forecast];
    const bounds = data.forecast.flatMap((item) => item.lower === null || item.upper === null ? [] : [item.lower, item.upper]);
    const amounts = points.map((point) => point.amount).concat(bounds);
    const min = Math.min(0, ...amounts);
    const max = Math.max(0, ...amounts);
    const y = (value: number) => 190 - (value - min) * 170 / (max - min || 1);
    const coordinate = (value: number, index: number) => `${25 + 590 * index / (points.length - 1)},${y(value)}`;
    const available = data.forecast.flatMap((item, index) =>
      item.lower === null || item.upper === null ? [] : [{ lower: item.lower, upper: item.upper, index: data.history.length + index }],
    );
    const upper = available.map((point) => coordinate(point.upper, point.index));
    const lower = available.map((point) => coordinate(point.lower, point.index)).reverse();
    return {
      zero: y(0),
      band: upper.concat(lower).join(' '),
      history: data.history.map((point, index) => coordinate(point.amount, index)).join(' '),
      future: points.slice(data.history.length - 1).map((point, index) => coordinate(point.amount, index + data.history.length - 1)).join(' '),
    };
  });

  constructor() {
    effect((cleanup) => {
      this.result.set(null);
      this.error.set('');
      const request = this.api.salesForecast(this.file()).subscribe({
        next: ({ result }) => this.result.set(result),
        error: (error) => this.error.set(error.error?.detail || 'Prévisions indisponibles.'),
      });
      cleanup(() => request.unsubscribe());
    });
  }
}
