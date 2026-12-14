// Light-only swatches remain available if a saved palette is temporarily unavailable in dark mode.
const shared = {
  slate: '#64748b', gray: '#6b7280', zinc: '#71717a', neutral: '#737373', stone: '#78716c',
  amber: '#d97706', yellow: '#ca8a04', sky: '#0284c7', blue: '#2563eb', indigo: '#4f46e5',
  violet: '#7c3aed', purple: '#9333ea', fuchsia: '#c026d3', pink: '#db2777', rose: '#e11d48', red: '#dc2626',
}

export const lightPalettes: Record<string, string> = {
  ...shared, lime: '#65a30d', green: '#16a34a', emerald: '#059669', teal: '#0d9488', cyan: '#0891b2',
}
export const darkPalettes: Record<string, string> = {
  ...shared, navy: '#1e3a8a', cobalt: '#1d4ed8', ice: '#60a5fa', periwinkle: '#818cf8', lavender: '#a78bfa',
}
