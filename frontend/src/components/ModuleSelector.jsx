import { Icon3D } from "./Icons3D";

/**
 * Post-login module selector displaying ONLY the two core modules:
 * 1. TRANSACTION INTELLIGENCE
 * 2. SPREADSHEET ANALYTICS
 */
export function ModuleSelector({ onSelectModule }) {
  return (
    <section className="module-selector-stage fade-in-up" aria-label="Module Selection">
      <div className="module-grid">
        <button
          type="button"
          className="module-card"
          onClick={() => onSelectModule("transactions")}
        >
          <div className="module-icon-ring">
            <Icon3D name="transactions" size={64} />
          </div>
          <h2>TRANSACTION INTELLIGENCE</h2>
        </button>

        <button
          type="button"
          className="module-card"
          onClick={() => onSelectModule("spreadsheet")}
        >
          <div className="module-icon-ring">
            <Icon3D name="spreadsheet" size={64} />
          </div>
          <h2>SPREADSHEET ANALYTICS</h2>
        </button>
      </div>
    </section>
  );
}
