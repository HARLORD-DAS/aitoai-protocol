import { useId } from "react";

/**
 * Cohesive 3D-style functional SVG icon suite for National Indian Bank.
 * Consistent navy, light-blue, orange, and white layered bevel/shadow aesthetic.
 * Kept strictly distinct from the official N ribbon logo.
 */
export function Icon3D({ name, size = 32, className = "" }) {
  const uid = useId().replace(/:/g, "");
  const navyGrad = `nib-navy-${uid}`;
  const blueGrad = `nib-blue-${uid}`;
  const orangeGrad = `nib-orange-${uid}`;
  const silverGrad = `nib-silver-${uid}`;
  const shadowId = `nib-shadow-${uid}`;

  const renderShape = () => {
    switch (name) {
      case "dashboard":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="6" y="7" width="16" height="16" rx="4.5" fill={`url(#${navyGrad})`} />
            <rect x="26" y="7" width="16" height="11" rx="4" fill={`url(#${orangeGrad})`} />
            <rect x="6" y="27" width="16" height="14" rx="4" fill={`url(#${blueGrad})`} />
            <rect x="26" y="22" width="16" height="19" rx="4.5" fill={`url(#${navyGrad})`} />
            <rect x="8.5" y="9.5" width="11" height="3" rx="1.5" fill="#ffffff" opacity="0.28" />
            <rect x="28.5" y="9.5" width="11" height="2.5" rx="1.2" fill="#ffffff" opacity="0.35" />
          </g>
        );

      case "transactions":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="5" y="10" width="38" height="28" rx="6" fill={`url(#${navyGrad})`} />
            <rect x="8" y="13" width="32" height="22" rx="4" fill={`url(#${silverGrad})`} opacity="0.18" />
            <path d="M13 20h17l-4-4" stroke="#60A5FA" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" fill="none" />
            <path d="M35 28H18l4 4" stroke="#FF7A1A" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" fill="none" />
          </g>
        );

      case "accounts":
        return (
          <g filter={`url(#${shadowId})`}>
            <path d="M24 5L6 14v4h36v-4L24 5z" fill={`url(#${orangeGrad})`} />
            <rect x="8" y="19" width="32" height="19" rx="3" fill={`url(#${navyGrad})`} />
            <rect x="12" y="22" width="4" height="12" rx="1.5" fill={`url(#${silverGrad})`} />
            <rect x="22" y="22" width="4" height="12" rx="1.5" fill={`url(#${silverGrad})`} />
            <rect x="32" y="22" width="4" height="12" rx="1.5" fill={`url(#${silverGrad})`} />
            <rect x="6" y="38" width="36" height="5" rx="2.5" fill={`url(#${blueGrad})`} />
          </g>
        );

      case "amountRanges":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="7" y="25" width="34" height="14" rx="4" fill={`url(#${navyGrad})`} />
            <rect x="9" y="17" width="30" height="13" rx="4" fill={`url(#${blueGrad})`} />
            <rect x="11" y="9" width="26" height="13" rx="4" fill={`url(#${orangeGrad})`} />
            <path d="M20 13.5h8M20 16.5h8M24 13.5c2 0 3 1.2 3 2.5s-1.2 2.5-3 2.5h-3l4.5 3.5" stroke="#ffffff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" fill="none" />
          </g>
        );

      case "upi":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="11" y="5" width="26" height="38" rx="6" fill={`url(#${navyGrad})`} />
            <rect x="14" y="9" width="20" height="27" rx="3" fill={`url(#${blueGrad})`} opacity="0.25" />
            <path d="M26 12L17 25h7l-2 11 9-13h-7l2-11z" fill={`url(#${orangeGrad})`} />
          </g>
        );

      case "neft":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="5" y="14" width="14" height="20" rx="4" fill={`url(#${navyGrad})`} />
            <rect x="29" y="14" width="14" height="20" rx="4" fill={`url(#${blueGrad})`} />
            <path d="M16 21h16l-3.5-3.5M32 27H16l3.5 3.5" stroke={`url(#${orangeGrad})`} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" fill="none" />
          </g>
        );

      case "netBanking":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="5" y="8" width="38" height="26" rx="5" fill={`url(#${navyGrad})`} />
            <rect x="8" y="12" width="32" height="17" rx="2.5" fill={`url(#${blueGrad})`} opacity="0.28" />
            <path d="M16 39h16" stroke={`url(#${navyGrad})`} strokeWidth="4" strokeLinecap="round" />
            <rect x="19" y="17" width="10" height="8" rx="2" fill={`url(#${orangeGrad})`} />
            <path d="M21.5 17v-2a2.5 2.5 0 015 0v2" stroke="#ffffff" strokeWidth="2" fill="none" />
          </g>
        );

      case "accountToAccount":
        return (
          <g filter={`url(#${shadowId})`}>
            <circle cx="14" cy="18" r="7" fill={`url(#${navyGrad})`} />
            <circle cx="34" cy="30" r="7" fill={`url(#${blueGrad})`} />
            <path d="M21 15c6 0 11 2 13 7" stroke={`url(#${orangeGrad})`} strokeWidth="3" strokeLinecap="round" fill="none" />
            <path d="M27 33c-6 0-11-2-13-7" stroke="#60A5FA" strokeWidth="3" strokeLinecap="round" fill="none" />
            <circle cx="14" cy="18" r="2.5" fill="#ffffff" />
            <circle cx="34" cy="30" r="2.5" fill="#ffffff" />
          </g>
        );

      case "imps":
        return (
          <g filter={`url(#${shadowId})`}>
            <circle cx="24" cy="24" r="18" fill={`url(#${navyGrad})`} />
            <path d="M26 11L16 26h8l-2 11 10-15h-8l2-11z" fill={`url(#${orangeGrad})`} />
          </g>
        );

      case "rtgs":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="6" y="10" width="36" height="28" rx="6" fill={`url(#${navyGrad})`} />
            <path d="M13 24h20M27 17l7 7-7 7" stroke={`url(#${orangeGrad})`} strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" fill="none" />
            <circle cx="14" cy="16" r="2.5" fill="#60A5FA" />
          </g>
        );

      case "analysis":
        return (
          <g filter={`url(#${shadowId})`}>
            <circle cx="21" cy="21" r="13" fill={`url(#${navyGrad})`} />
            <circle cx="21" cy="21" r="8" fill={`url(#${blueGrad})`} opacity="0.35" />
            <path d="M16 24l3.5-4.5 3.5 2.5 4-5.5" stroke={`url(#${orangeGrad})`} strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" fill="none" />
            <path d="M30.5 30.5L40 40" stroke={`url(#${orangeGrad})`} strokeWidth="5" strokeLinecap="round" />
          </g>
        );

      case "fraud":
        return (
          <g filter={`url(#${shadowId})`}>
            <path d="M24 5l15 6v11c0 10-6.4 18.2-15 21-8.6-2.8-15-11-15-21V11l15-6z" fill={`url(#${navyGrad})`} />
            <path d="M24 10l10 4v7.5c0 7.2-4.4 13.2-10 15.4-5.6-2.2-10-8.2-10-15.4V14l10-4z" fill={`url(#${blueGrad})`} opacity="0.24" />
            <path d="M24 16v9" stroke={`url(#${orangeGrad})`} strokeWidth="3.4" strokeLinecap="round" />
            <circle cx="24" cy="30.5" r="2.2" fill={`url(#${orangeGrad})`} />
          </g>
        );

      case "compliance":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="8" y="6" width="32" height="36" rx="5" fill={`url(#${navyGrad})`} />
            <rect x="14" y="13" width="20" height="3.5" rx="1.7" fill="#93C5FD" />
            <rect x="14" y="20" width="14" height="3.5" rx="1.7" fill="#93C5FD" opacity="0.7" />
            <circle cx="33" cy="33" r="9" fill={`url(#${orangeGrad})`} />
            <path d="M29.2 33l2.6 2.6 5-5" stroke="#ffffff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" fill="none" />
          </g>
        );

      case "verification":
        return (
          <g filter={`url(#${shadowId})`}>
            <path d="M24 5l5.5 4.2 6.8-.5 2.5 6.4 5.7 3.8-1.5 6.7 3.5 5.9-4.9 4.9.3 6.8-6.6 1.8-3.9 5.6-6.9-1.1-5.8 3.9-5.8-3.9-6.9 1.1-3.9-5.6-6.6-1.8.3-6.8-4.9-4.9 3.5-5.9-1.5-6.7 5.7-3.8 2.5-6.4 6.8.5z" fill={`url(#${navyGrad})`} />
            <circle cx="24" cy="24" r="12" fill={`url(#${blueGrad})`} opacity="0.3" />
            <path d="M17.5 24.5l4.5 4.5 9-9.5" stroke={`url(#${orangeGrad})`} strokeWidth="3.8" strokeLinecap="round" strokeLinejoin="round" fill="none" />
          </g>
        );

      case "reports":
        return (
          <g filter={`url(#${shadowId})`}>
            <path d="M10 6h20l10 10v26a4 4 0 01-4 4H10a4 4 0 01-4-4V10a4 4 0 014-4z" fill={`url(#${navyGrad})`} />
            <path d="M30 6v10h10z" fill={`url(#${orangeGrad})`} />
            <rect x="13" y="21" width="19" height="3.5" rx="1.7" fill="#93C5FD" />
            <rect x="13" y="28" width="19" height="3.5" rx="1.7" fill="#93C5FD" opacity="0.75" />
            <rect x="13" y="35" width="12" height="3.5" rx="1.7" fill={`url(#${orangeGrad})`} />
          </g>
        );

      case "history":
        return (
          <g filter={`url(#${shadowId})`}>
            <circle cx="24" cy="24" r="17" fill={`url(#${navyGrad})`} />
            <circle cx="24" cy="24" r="12" fill={`url(#${blueGrad})`} opacity="0.22" />
            <path d="M24 14v10l6.5 4" stroke={`url(#${orangeGrad})`} strokeWidth="3.4" strokeLinecap="round" strokeLinejoin="round" fill="none" />
            <circle cx="24" cy="24" r="2.2" fill="#ffffff" />
          </g>
        );

      case "profile":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="6" y="6" width="36" height="36" rx="10" fill={`url(#${navyGrad})`} />
            <circle cx="24" cy="18" r="6.5" fill={`url(#${orangeGrad})`} />
            <path d="M13 36c1.5-5.8 5.8-8.5 11-8.5s9.5 2.7 11 8.5" fill={`url(#${blueGrad})`} />
          </g>
        );

      case "spreadsheet":
        return (
          <g filter={`url(#${shadowId})`}>
            <rect x="6" y="6" width="36" height="36" rx="6" fill={`url(#${navyGrad})`} />
            <rect x="10" y="10" width="28" height="7" rx="2" fill={`url(#${orangeGrad})`} />
            <rect x="10" y="20" width="12" height="7" rx="2" fill={`url(#${blueGrad})`} />
            <rect x="25" y="20" width="13" height="7" rx="2" fill={`url(#${silverGrad})`} opacity="0.88" />
            <rect x="10" y="30" width="12" height="7" rx="2" fill={`url(#${silverGrad})`} opacity="0.88" />
            <rect x="25" y="30" width="13" height="7" rx="2" fill={`url(#${blueGrad})`} />
          </g>
        );

      case "settings":
      default:
        return (
          <g filter={`url(#${shadowId})`}>
            <circle cx="24" cy="24" r="15" fill={`url(#${navyGrad})`} />
            <circle cx="24" cy="24" r="9.5" fill={`url(#${blueGrad})`} opacity="0.35" />
            <circle cx="24" cy="24" r="5" fill={`url(#${orangeGrad})`} />
          </g>
        );
    }
  };

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      className={`icon-3d ${className}`.trim()}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={navyGrad} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#1D447B" />
          <stop offset="100%" stopColor="#0A1D3B" />
        </linearGradient>
        <linearGradient id={blueGrad} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#60A5FA" />
          <stop offset="100%" stopColor="#2563EB" />
        </linearGradient>
        <linearGradient id={orangeGrad} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#FF8A33" />
          <stop offset="100%" stopColor="#EA580C" />
        </linearGradient>
        <linearGradient id={silverGrad} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#FFFFFF" />
          <stop offset="100%" stopColor="#CBD5E1" />
        </linearGradient>
        <filter id={shadowId} x="-15%" y="-15%" width="130%" height="135%">
          <feDropShadow dx="0" dy="2.5" stdDeviation="2" floodColor="#0A1D3B" floodOpacity="0.28" />
        </filter>
      </defs>
      {renderShape()}
    </svg>
  );
}

export function PaymentModeIcon3D({ mode, size = 24 }) {
  const key = {
    UPI: "upi",
    NEFT: "neft",
    "Net Banking": "netBanking",
    "Account to Account": "accountToAccount",
    IMPS: "imps",
    RTGS: "rtgs",
  }[mode] || "transactions";

  return <Icon3D name={key} size={size} />;
}
