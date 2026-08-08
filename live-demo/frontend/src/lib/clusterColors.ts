// Fixed palette of complete Tailwind class strings (Tailwind's scanner needs
// literal class names in source — dynamic template interpolation would be
// invisible to it). We hash the cluster name to a stable palette entry.

interface ClusterStyle {
  text: string;
  bg: string;
  border: string;
}

// Each `text` value pairs a dark-theme tone (readable on near-black glass)
// with a `light:` variant (readable on the light theme's near-white glass) —
// see the `light:` custom variant defined in index.css.
const CLUSTER_PALETTE: ClusterStyle[] = [
  { text: "text-violet-300 light:text-violet-700", bg: "bg-violet-500/10", border: "border-violet-500/30" },
  { text: "text-cyan-300 light:text-cyan-700", bg: "bg-cyan-500/10", border: "border-cyan-500/30" },
  { text: "text-pink-300 light:text-pink-700", bg: "bg-pink-500/10", border: "border-pink-500/30" },
  { text: "text-emerald-300 light:text-emerald-700", bg: "bg-emerald-500/10", border: "border-emerald-500/30" },
  { text: "text-sky-300 light:text-sky-700", bg: "bg-sky-500/10", border: "border-sky-500/30" },
  { text: "text-fuchsia-300 light:text-fuchsia-700", bg: "bg-fuchsia-500/10", border: "border-fuchsia-500/30" },
  { text: "text-lime-300 light:text-lime-800", bg: "bg-lime-500/10", border: "border-lime-500/30" },
  { text: "text-orange-300 light:text-orange-700", bg: "bg-orange-500/10", border: "border-orange-500/30" },
  { text: "text-indigo-300 light:text-indigo-700", bg: "bg-indigo-500/10", border: "border-indigo-500/30" },
  { text: "text-teal-300 light:text-teal-700", bg: "bg-teal-500/10", border: "border-teal-500/30" },
];

export function clusterStyle(cluster: string): ClusterStyle {
  let hash = 0;
  for (let i = 0; i < cluster.length; i++) {
    hash = (hash * 31 + cluster.charCodeAt(i)) >>> 0;
  }
  return CLUSTER_PALETTE[hash % CLUSTER_PALETTE.length];
}
