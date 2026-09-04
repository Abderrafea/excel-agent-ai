import { CommonModule } from '@angular/common';
import { Component, effect, inject, input, output, signal } from '@angular/core';
import { AgentApiService, SalesSource, SalesSourcePage } from '../services/agent-api.service';

@Component({
  selector: 'app-sales-sources',
  imports: [CommonModule],
  template: `
    <aside class="workbook-panel source-drawer" aria-label="Sources Excel" (keydown.escape)="closed.emit()">
      <div class="workbook-actions">
        <h3>Sources · {{ source().title }}</h3>
        <button type="button" class="secondary-button" (click)="closed.emit()">Fermer</button>
      </div>
      @if (page(); as result) {
        <p>{{ result.sheet }} · {{ result.count }} lignes · {{ result.total | number:'1.2-2':'fr' }} DH</p>
        <p>{{ result.formula }}</p>
        @for (filter of result.filters | keyvalue; track filter.key) {
          <span class="source-filter">{{ labels[filter.key] || filter.key }} · {{ filter.value ?? 'Sans valeur' }}</span>
        }
        <div class="table-scroll">
          <table>
            <thead><tr><th>Ligne Excel</th><th>{{ result.columns['Date'] || 'Date' }}</th>
              <th>{{ result.columns['Client'] || 'Client' }}</th><th>{{ result.columns['Produit'] || 'Produit' }}</th>
              <th>{{ result.columns['Chiffre_Affaires'] || 'Montant' }}</th></tr></thead>
            <tbody>@for (item of result.rows; track item.row) {
              <tr><td>{{ item.row }}</td><td>{{ item.date }}</td><td>{{ item.client }}</td>
                <td>{{ item.product }}</td><td>
                {{ item.amount | number:'1.2-2':'fr' }}
                @if (result.column_letters['Chiffre_Affaires']; as column) { <small> · {{ column }}{{ item.row }}</small> }
              </td></tr>
            }</tbody>
          </table>
        </div>
        <div class="workbook-actions">
          <button type="button" class="secondary-button" [disabled]="!result.offset" (click)="offset.set(result.offset - result.limit)">Précédent</button>
          <button type="button" class="secondary-button" [disabled]="result.offset + result.limit >= result.count" (click)="offset.set(result.offset + result.limit)">Suivant</button>
        </div>
      } @else { <p role="status">{{ error() || 'Chargement…' }}</p> }
    </aside>
  `,
  styleUrl: './workbook.scss',
})
export class SalesSourcesComponent {
  private readonly api = inject(AgentApiService);
  readonly source = input.required<SalesSource>();
  readonly closed = output<void>();
  readonly page = signal<SalesSourcePage | null>(null);
  readonly offset = signal(0);
  readonly error = signal('');
  readonly labels: Record<string, string> = { month: 'Mois', start: 'Du', end: 'Au' };
  private previousSource?: SalesSource;

  constructor() {
    effect((cleanup) => {
      const source = this.source();
      if (source !== this.previousSource) {
        this.previousSource = source;
        this.offset.set(0);
      }
      this.page.set(null);
      this.error.set('');
      const request = this.api.salesSource(source, this.offset()).subscribe({
        next: (page) => this.page.set(page),
        error: (error) => this.error.set(error.error?.detail || 'Sources indisponibles.'),
      });
      cleanup(() => request.unsubscribe());
    });
  }
}
