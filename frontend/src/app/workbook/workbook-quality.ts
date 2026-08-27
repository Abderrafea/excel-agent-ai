import { Component, effect, inject, input, signal } from '@angular/core';
import { catchError, of } from 'rxjs';
import { AgentApiService, WorkbookQuality } from '../services/agent-api.service';

@Component({
  selector: 'app-workbook-quality',
  template: `
    <section class="workbook-panel">
      <h3>Qualité des données</h3>
      @if (report(); as quality) {
        <p>{{ quality.sheet }} · {{ quality.row_count }} lignes</p>
        @if (quality.missing_columns.length) { <p>Colonnes à associer · {{ quality.missing_columns.join(', ') }}</p> }
        @if (quality.issues.length) {
          <div class="table-scroll">
            <table>
              <thead><tr><th>Problème</th><th>Gravité</th><th>Colonne</th><th>Nombre</th><th>Lignes Excel</th><th>Effet</th></tr></thead>
              <tbody>
                @for (issue of quality.issues; track issue.code + issue.field) {
                  <tr><td>{{ labels[issue.code] }}</td><td>{{ labels[issue.severity] }}</td><td>{{ issue.column || 'Toutes' }}</td>
                    <td>{{ issue.count }}</td><td>{{ issue.rows.join(', ') || '—' }}</td><td>{{ issue.impact }}</td></tr>
                }
              </tbody>
            </table>
          </div>
          <div class="workbook-actions">
            <button type="button" class="secondary-button" [disabled]="!offset()" (click)="offset.set(offset() - quality.limit)">Précédent</button>
            <button type="button" class="secondary-button" [disabled]="!hasMore(quality)" (click)="offset.set(offset() + quality.limit)">Suivant</button>
          </div>
        } @else { <p>Aucune anomalie détectée.</p> }
      } @else { <p role="status">{{ error() || 'Chargement…' }}</p> }
    </section>
  `,
  styleUrl: './workbook.scss',
})
export class WorkbookQualityComponent {
  private readonly api = inject(AgentApiService);
  readonly file = input.required<string>();
  readonly report = signal<WorkbookQuality | null>(null);
  readonly error = signal('');
  readonly offset = signal(0);
  readonly labels: Record<string, string> = {
    missing: 'Valeur manquante', invalid: 'Valeur invalide', duplicate: 'Doublon',
    unmatched: 'Référence introuvable', outlier: 'Valeur atypique',
    warning: 'Attention', error: 'Erreur', info: 'Information',
  };
  private previousFile = '';

  constructor() {
    effect((cleanup) => {
      const file = this.file();
      if (file !== this.previousFile) {
        this.previousFile = file;
        this.offset.set(0);
      }
      this.report.set(null);
      this.error.set('');
      const request = this.api.workbookQuality(file, this.offset()).pipe(
        catchError(() => { this.error.set('Impossible de charger la qualité du fichier.'); return of(null); }),
      ).subscribe((report) => this.report.set(report));
      cleanup(() => request.unsubscribe());
    });
  }

  hasMore(report: WorkbookQuality): boolean {
    return report.issues.some((issue) => issue.count > report.offset + report.limit);
  }
}
