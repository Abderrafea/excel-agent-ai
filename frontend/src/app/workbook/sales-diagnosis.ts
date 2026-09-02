import { CommonModule } from '@angular/common';
import { Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AgentApiService, SalesDiagnosis, SalesSource } from '../services/agent-api.service';

@Component({
  selector: 'app-sales-diagnosis',
  imports: [CommonModule, FormsModule],
  template: `
    <section class="workbook-panel">
      <h3>Diagnostic des ventes</h3>
      @if (months().length) {
        <div class="workbook-grid">
          <label>Mois de référence <select [(ngModel)]="previous">
            @for (month of months(); track month) { <option>{{ month }}</option> }
          </select></label>
          <label>Mois analysé <select [(ngModel)]="current">
            @for (month of months(); track month) { <option>{{ month }}</option> }
          </select></label>
          <button type="button" class="primary-button" [disabled]="busy()" (click)="compare()">Comparer</button>
        </div>
      }
      @if (busy()) { <p role="status">Calcul du diagnostic…</p> }
      @if (error()) { <p role="alert">{{ error() }}</p> }
      @if (result(); as data) {
        <p><strong>{{ data.change | number:'1.2-2':'fr' }} DH</strong>
          @if (data.percent !== null) { · {{ data.percent | number:'1.0-2':'fr' }} % }
        </p>
        <p>{{ data.previous_transactions }} → {{ data.current_transactions }} transactions · Panier moyen
          {{ data.previous_basket | number:'1.2-2':'fr' }} → {{ data.current_basket | number:'1.2-2':'fr' }} DH
        </p>
        @for (warning of data.warnings; track warning) { <p>{{ warning }}</p> }
        <div class="workbook-actions">
          @for (reference of data.sources; track reference.title) {
            <button type="button" class="secondary-button" (click)="source.emit(reference)">{{ reference.title }}</button>
          }
        </div>
        <label>Contributions
          <select (change)="dimension.set($any($event.target).value)" [value]="dimension()">
            <option value="clients">Par client</option><option value="products">Par produit</option>
          </select>
        </label>
        @if (contributions().length) {
          <div class="table-scroll">
            <svg viewBox="0 0 640 225" class="analysis-chart" role="group" aria-label="Graphique en cascade">
              <line x1="0" x2="640" [attr.y1]="waterfall().zero" [attr.y2]="waterfall().zero" stroke="currentColor" opacity=".4"/>
              @for (bar of waterfall().bars; track $index) {
                <rect [attr.x]="bar.x" [attr.y]="bar.y" [attr.width]="bar.width" [attr.height]="bar.height" [attr.fill]="bar.color"
                  [attr.tabindex]="bar.references.length ? 0 : null" [attr.role]="bar.references.length ? 'button' : null"
                  [attr.aria-label]="bar.label" (click)="inspect(bar.references)" (keydown.enter)="inspect(bar.references)">
                  <title>{{ bar.label }} · {{ bar.value | number:'1.2-2':'fr' }} DH</title>
                </rect>
                <text [attr.x]="bar.x + bar.width / 2" y="215" text-anchor="middle" fill="currentColor" font-size="12">{{ bar.label | slice:0:12 }}</text>
              }
            </svg>
          </div>
          @if (selectedReferences().length) {
            <div class="workbook-actions">
              @for (reference of selectedReferences(); track reference.title) {
                <button type="button" class="secondary-button" (click)="source.emit(reference)">{{ reference.title }}</button>
              }
            </div>
          }
          <div class="table-scroll"><table>
            <thead><tr><th>Nom</th><th>Référence</th><th>Mois analysé</th><th>Variation</th><th>Statut</th><th>Sources</th></tr></thead>
            <tbody>@for (item of contributions(); track item.label) {
              <tr><td>{{ item.label || 'Sans valeur' }}</td><td>{{ item.previous | number:'1.2-2':'fr' }}</td>
                <td>{{ item.current | number:'1.2-2':'fr' }}</td><td>{{ item.change | number:'1.2-2':'fr' }}</td>
                <td>{{ status[item.status] }}</td><td>
                  @for (reference of item.sources; track reference.title) {
                    <button class="secondary-button" type="button" (click)="source.emit(reference)">{{ reference.filters['month'] }}</button>
                  }
                </td></tr>
            }</tbody>
          </table></div>
        } @else { <p>Associez la colonne correspondante pour obtenir cette décomposition.</p> }
      }
    </section>
  `,
  styleUrl: './workbook.scss',
})
export class SalesDiagnosisComponent {
  private readonly api = inject(AgentApiService);
  readonly file = input.required<string>();
  readonly source = output<SalesSource>();
  readonly selectedReferences = signal<SalesSource[]>([]);
  readonly result = signal<SalesDiagnosis | null>(null);
  readonly months = signal<string[]>([]);
  readonly busy = signal(false);
  readonly error = signal('');
  readonly dimension = signal<'clients' | 'products'>('clients');
  readonly contributions = computed(() => this.result()?.[this.dimension()] ?? []);
  readonly status = { new: 'Nouveau', lost: 'Sans vente', active: 'Actif' };
  previous = '';
  current = '';
  private readonly selection = signal({ previous: '', current: '' });
  private previousFile = '';

  readonly waterfall = computed(() => {
    const data = this.result();
    if (!data) return { zero: 190, bars: [] };
    const displayed = this.contributions().slice(0, 5);
    const rest = this.contributions().slice(5);
    const changes = displayed.map((item) => ({ label: item.label || 'Sans valeur', value: item.change, references: item.sources }));
    if (rest.length) changes.push({ label: 'Autres', value: rest.reduce((sum, item) => sum + item.change, 0), references: [] });
    let cursor = data.previous;
    const steps = [{ label: data.previous_month, value: cursor, start: 0, end: cursor, color: 'var(--brand)', references: data.sources.slice(0, 1) }];
    for (const change of changes) {
      const end = cursor + change.value;
      steps.push({ ...change, start: cursor, end, color: change.value < 0 ? 'var(--red)' : 'var(--green, var(--brand))' });
      cursor = end;
    }
    steps.push({ label: data.current_month, value: data.current, start: 0, end: data.current, color: 'var(--brand)', references: data.sources.slice(1) });
    const endpoints = steps.flatMap((step) => [step.start, step.end]);
    const min = Math.min(0, ...endpoints);
    const max = Math.max(0, ...endpoints);
    const scale = (value: number) => 190 - (value - min) * 170 / (max - min || 1);
    const width = 640 / steps.length;
    return {
      zero: scale(0),
      bars: steps.map((step, index) => ({
        ...step, x: index * width + width * .15, width: width * .7,
        y: Math.min(scale(step.start), scale(step.end)), height: Math.max(1, Math.abs(scale(step.end) - scale(step.start))),
      })),
    };
  });

  constructor() {
    effect((cleanup) => {
      const file = this.file();
      if (this.previousFile !== file) {
        this.previousFile = file;
        this.months.set([]);
        this.selection.set({ previous: '', current: '' });
      }
      const { previous, current } = this.selection();
      this.busy.set(true);
      this.error.set('');
      this.result.set(null);
      this.selectedReferences.set([]);
      const request = this.api.salesDiagnosis(file, previous, current).subscribe({
        next: ({ result }) => {
          this.result.set(result);
          this.months.set(result.months);
          this.previous = result.previous_month;
          this.current = result.current_month;
          this.busy.set(false);
        },
        error: (error) => {
          this.error.set(error.error?.detail || 'Diagnostic indisponible.');
          this.busy.set(false);
        },
      });
      cleanup(() => request.unsubscribe());
    });
  }

  inspect(references: SalesSource[]): void {
    this.selectedReferences.set(references);
    if (references.length === 1) this.source.emit(references[0]);
  }

  compare(): void {
    this.selection.set({ previous: this.previous, current: this.current });
  }
}
