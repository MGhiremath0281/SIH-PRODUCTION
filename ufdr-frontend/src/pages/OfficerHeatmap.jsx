import PageSection from "../components/PageSection";
import { useApi } from "../hooks/useApi";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
  CartesianGrid,
  AreaChart, // Using AreaChart for flow/distribution
  Area,
  ScatterChart, // Re-including Scatter for individual points over the area
  Scatter,
} from "recharts";

export default function OfficerHeatmap() {
  const { data, loading, error } = useApi("/heatmap/");

  // Sort data by score ascending to create a clear visual progression/distribution
  const heatData = data?.heatmap
    ? [...data.heatmap].sort((a, b) => a.heat_score - b.heat_score)
    : [];

  // 🎨 Chroma-Key/Glowing Color Palette for Dark Background
  const colorMap = [
    { score: 80, color: "#FBBF24", text: "#FFFBEB" }, // Glowing Gold (High)
    { score: 60, color: "#E879F9", text: "#FCE7F3" }, // Bright Magenta
    { score: 40, color: "#34D399", text: "#ECFDF5" }, // Mint Green
    { score: 20, color: "#22D3EE", text: "#ECFEFF" }, // Neon Cyan
    { score: 0, color: "#9CA3AF", text: "#F9FAFB" },  // Neutral Gray (Lowest)
  ];

  // Function to get the color based on score threshold
  const getHeatColor = (score) => {
    const found = colorMap.find((c) => score >= c.score);
    return found ? found.color : colorMap[colorMap.length - 1].color;
  };
  
  // Function to determine text color for the heat map list (not needed for charts)
  const getHeatTextColor = (score) => {
    const found = colorMap.find((c) => score >= c.score);
    return found ? found.text : colorMap[colorMap.length - 1].text;
  };

  // 📝 Custom Tooltip Component (Minimalist Dark/Glow)
  const CustomTooltip = ({ active, payload, label }) => {
    if (active && payload && payload.length) {
      // Use the color of the active element
      const color = payload[0].stroke || payload[0].fill || payload[0].payload.color;
      return (
        <div
          style={{
            backgroundColor: "rgba(31, 41, 55, 0.95)", // Slightly transparent dark
            border: `1px solid ${color}`, 
            padding: "12px",
            borderRadius: "10px",
            boxShadow: "0 6px 20px rgba(0,0,0,0.8)",
            backdropFilter: "blur(5px)",
          }}
        >
          <p style={{ fontWeight: "bold", margin: "0 0 4px 0", color: "#F3F4F6" }}>
            {payload[0].payload.officer || label}
          </p>
          <p style={{ margin: 0, color: color, fontSize: '14px' }}>
            Score: <span style={{ fontWeight: "bold" }}>{payload[0].value}</span>
          </p>
        </div>
      );
    }
    return null;
  };

  // Dark Mode Style Constants
  const darkContainerStyle = {
    backgroundColor: "#111827", // Even darker primary background
    color: "#F3F4F6",
    padding: "40px",
    borderRadius: "20px",
    marginTop: "20px",
    boxShadow: "0 10px 40px rgba(0,0,0,0.7)",
  };
  // Minimalist axis/grid
  const chartAxisStroke = "rgba(75, 85, 99, 0.4)"; 
  const chartTextStyle = { fill: "#D1D5DB", fontSize: 12 };

  return (
    <PageSection title="Officer Engagement Heatmap">
      {/* ... (Loading/Error/No Data handling remains the same) ... */}
      {loading && <p>Loading heatmap…</p>}
      {error && <p>Unable to load heatmap.</p>}
      {!loading && !error && heatData.length === 0 && (
        <p>No heatmap data available</p>
      )}

      {!loading && !error && heatData.length > 0 && (
        <div style={darkContainerStyle}>
          
          {/* Define Gradients for Advanced Fills */}
          <svg style={{ height: 0 }}>
            <defs>
              {/* Linear Gradient for Bar Chart (Left to Right Glow) */}
              {heatData.map((entry, index) => {
                const color = getHeatColor(entry.heat_score);
                return (
                  <linearGradient 
                    key={`bar-grad-${index}`} 
                    id={`barColor-${index}`} 
                    x1="0" y1="0" x2="1" y2="0"
                  >
                    <stop offset="0%" stopColor={color} stopOpacity={0.15} />
                    <stop offset="100%" stopColor={color} stopOpacity={0.9} />
                  </linearGradient>
                );
              })}
              {/* Area Gradient for Distribution Chart (Bottom to Top Fade) */}
              <linearGradient id="areaColor" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#8B5CF6" stopOpacity={0.8} />
                <stop offset="95%" stopColor="#8B5CF6" stopOpacity={0.05} />
              </linearGradient>
              {/* Radial Gradient for Scatter Points (Internal Glow) */}
               <radialGradient id="scatterGlow">
                <stop offset="0%" stopColor="#FDE68A" stopOpacity={1} />
                <stop offset="100%" stopColor="#CA8A04" stopOpacity={0.6} />
              </radialGradient>
            </defs>
          </svg>

          {/* ## 🚀 Glowing Horizontal Bar Chart (Individual Scores) */}
          <h3 style={{ color: "#9CA3AF", marginBottom: "30px", borderBottom: "1px solid #374151", paddingBottom: "15px" }}>
            Individual Officer Engagement Ranks
          </h3>
          <div style={{ width: "100%", height: "450px" }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={heatData}
                layout="vertical"
                margin={{ top: 10, right: 30, left: 100, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="5 5" stroke={chartAxisStroke} horizontal={false} />
                <XAxis
                  type="number"
                  stroke={chartAxisStroke}
                  tick={chartTextStyle}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  type="category"
                  dataKey="officer"
                  width={140}
                  stroke={chartAxisStroke}
                  tick={chartTextStyle}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip content={<CustomTooltip />} cursor={{ fill: 'rgba(55, 65, 81, 0.5)', stroke: 'none' }} />

                <Bar
                  dataKey="heat_score"
                  radius={[0, 12, 12, 0]} // Highly rounded edge
                  barSize={20}
                >
                  {heatData.map((entry, index) => (
                    // Use the custom linear gradient fill
                    <Cell 
                      key={`cell-${index}`} 
                      fill={`url(#barColor-${index})`} 
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          <hr style={{ borderTop: `1px solid ${chartAxisStroke}`, margin: "50px 0" }} />

          {/* ## 🌌 Area & Scatter Chart (Score Distribution Flow) */}
          <h3 style={{ color: "#9CA3AF", marginBottom: "30px", marginTop: "40px", borderBottom: "1px solid #374151", paddingBottom: "15px" }}>
            Score Distribution Flow
          </h3>
          <div style={{ width: "100%", height: "300px" }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={heatData.map((d, i) => ({ ...d, rank: i + 1, color: getHeatColor(d.heat_score) }))}
                margin={{ top: 10, right: 30, left: 0, bottom: 0 }}
              >
                <CartesianGrid stroke={chartAxisStroke} strokeDasharray="3 3" vertical={false} />
                <XAxis 
                  dataKey="rank" 
                  name="Officer Rank"
                  type="number"
                  stroke={chartAxisStroke}
                  tick={chartTextStyle}
                  tickFormatter={(val) => `R${val}`}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  dataKey="heat_score"
                  name="Score"
                  type="number"
                  stroke={chartAxisStroke}
                  tick={chartTextStyle}
                  axisLine={false}
                  tickLine={false}
                  domain={[0, 100]}
                />
                <Tooltip content={<CustomTooltip />} cursor={{ strokeDasharray: '4 4', stroke: '#9CA3AF' }} />
                
                {/* Area under the curve */}
                <Area 
                    type="monotone" 
                    dataKey="heat_score" 
                    stroke="#8B5CF6" 
                    fill="url(#areaColor)" 
                    strokeWidth={2}
                />
                
                {/* Scatter points for precise scores and better visual focus */}
                <Scatter 
                    dataKey="heat_score"
                    name="Score" 
                    data={heatData.map((d, i) => ({ ...d, rank: i + 1, color: getHeatColor(d.heat_score) }))}
                >
                    {heatData.map((entry, index) => (
                        <Cell 
                            key={`scatter-${index}`} 
                            fill={entry.color} // Use the color from the data map
                            stroke="#111827" 
                            strokeWidth={3}
                            // Optional: Use a fixed size or ZAxis for size modulation
                            r={6} 
                        />
                    ))}
                </Scatter>
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </PageSection>
  );
}