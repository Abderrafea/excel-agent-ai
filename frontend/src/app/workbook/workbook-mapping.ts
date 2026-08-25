import { Component, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AgentApiService, WorkbookJoin, WorkbookStructure } from '../services/agent-api.service';

@Component({
  selector: 'app-workbook-mapping',
  imports: [FormsModule],
  template: `
    <section class="workbook-panel">
      <h3>Colonnes et feuilles</h3>
      @if (structure(); as data) {
        <label>Feuille de ventes
          <select [ngModel]="data.mapping.sheet" (ngModelChange)="changeSheet(data, $event)">
            @for (sheet of data.sheets; track sheet.name) { <option>{{ sheet.name }}</option> }
          </select>
        </label>
        <div class="workbook-grid">
          @for (field of fields; track field.key) {
            <label>{{ field.label }}
              <select [(ngModel)]="data.mapping.columns[field.key]">
                <option value="">Aucune</option>
                @for (column of columns(data, data.mapping.sheet); track column) { <option>{{ column }}</option> }
              </select>
            </label>
          }
        </div>
        @for (field of dimensions; track field) {
          <label>Feuille de correspondance · {{ field }}
            <select [ngModel]="data.mapping.joins[field]?.sheet || ''" (ngModelChange)="changeJoin(data, field, $event)">
              <option value="">Aucune</option>
              @for (sheet of data.sheets; track sheet.name) {
                @if (sheet.name !== data.mapping.sheet) { <option>{{ sheet.name }}</option> }
              }
            </select>
          </label>
          @if (data.mapping.joins[field]; as join) {
            <div class="workbook-grid">
              <label>Clé dans les ventes
                <select [(ngModel)]="join.sales_key"><option value="">Choisir</option>
                  @for (column of columns(data, data.mapping.sheet); track column) { <option>{{ column }}</option> }
                </select>
              </label>
              @for (property of joinFields; track property.key) {
                <label>{{ property.label }}
                  <select [(ngModel)]="join[property.key]"><option value="">Choisir</option>
                    @for (column of columns(data, join.sheet); track column) { <option>{{ column }}</option> }
                  </select>
                </label>
              }
            </div>
          }
        }
        <div class="workbook-actions">
          <button type="button" class="secondary-button" [disabled]="busy()" (click)="suggest(data)">Analyser avec l’IA</button>
          <button type="button" class="primary-button" [disabled]="busy()" (click)="save(data)">Enregistrer</button>
        </div>
      }
      @if (busy()) { <p role="status">Chargement…</p> }
      @if (message()) { <p role="status">{{ message() }}</p> }
    </section>
  `,
  styleUrl: './workbook.scss',
})
export class WorkbookMappingComponent {
  private readonly api = inject(AgentApiService);
  readonly file = input.required<string>();
  readonly saved = output<void>();
  readonly structure = signal<WorkbookStructure | null>(null);
  readonly busy = signal(false);
  readonly message = signal('');
  readonly fields = [
    { key: 'Date', label: 'Date' }, { key: 'Chiffre_Affaires', label: 'Chiffre d’affaires' },
    { key: 'Client', label: 'Client' }, { key: 'Produit', label: 'Produit' },
    { key: 'Quantite', label: 'Quantité' },
  ];
  readonly dimensions = ['Client', 'Produit'];
  readonly joinFields = [
    { key: 'lookup_key', label: 'Clé dans la feuille liée' },
    { key: 'label', label: 'Colonne du nom' },
  ] as const;

  constructor() {
    effect((cleanup) => {
      const file = this.file();
      this.structure.set(null);
      this.busy.set(true);
      this.message.set('');
      const request = this.api.workbookStructure(file).subscribe({
        next: (data) => { this.structure.set(data); this.busy.set(false); },
        error: (error) => this.fail(error),
      });
      cleanup(() => request.unsubscribe());
    });
  }

  columns(data: WorkbookStructure, sheet: string): string[] {
    return data.sheets.find((item) => item.name === sheet)?.columns ?? [];
  }

  changeSheet(data: WorkbookStructure, sheet: string): void {
    data.mapping = { sheet, columns: {}, joins: {} };
  }

  changeJoin(data: WorkbookStructure, field: string, sheet: string): void {
    if (!sheet) {
      delete data.mapping.joins[field];
      return;
    }
    const join: WorkbookJoin = { sheet, sales_key: '', lookup_key: '', label: '' };
    data.mapping.joins[field] = join;
  }

  suggest(data: WorkbookStructure): void {
    this.busy.set(true);
    this.message.set('');
    const file = this.file();
    this.api.suggestWorkbookMapping(file).subscribe({
      next: ({ mapping }) => {
        if (file !== this.file()) return;
        data.mapping = mapping;
        this.busy.set(false);
      },
      error: (error) => { if (file === this.file()) this.fail(error); },
    });
  }

  save(data: WorkbookStructure): void {
    this.busy.set(true);
    this.message.set('');
    const file = this.file();
    const columns = Object.fromEntries(Object.entries(data.mapping.columns).filter(([, value]) => value));
    this.api.saveWorkbookMapping(file, { ...data.mapping, columns }).subscribe({
      next: () => {
        if (file !== this.file()) return;
        this.message.set('Correspondances enregistrées.');
        this.busy.set(false);
        this.saved.emit();
      },
      error: (error) => { if (file === this.file()) this.fail(error); },
    });
  }

  private fail(error: { error?: { detail?: unknown } }): void {
    const detail = error.error?.detail;
    this.message.set(typeof detail === 'string' ? detail : 'Impossible de charger ou d’enregistrer les correspondances.');
    this.busy.set(false);
  }
}
