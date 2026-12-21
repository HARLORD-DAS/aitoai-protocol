/**
 * Official National Indian Bank N ribbon logo component.
 * Uses the exact uploaded transparent PNG without cropping, stretching, or redesigning.
 * When placed on a light/white surface, wraps inside a crisp navy container so the white ribbon stays legible.
 */
export function BrandLogo({ size = "md", surface = "navy", className = "" }) {
  return (
    <span className={`nib-logo-wrap nib-logo-${size} nib-logo-on-${surface} ${className}`.trim()}>
      <img
        src="/assets/national-indian-bank-logo.png"
        alt="National Indian Bank Official Logo"
        className="nib-logo-img"
      />
    </span>
  );
}
