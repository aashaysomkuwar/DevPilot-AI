export function Terrain() {
  return (
    <svg
      viewBox="0 0 540 190"
      preserveAspectRatio="none"
      className="terrain"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="wire">
          <stop stopColor="#8054ff" stopOpacity="0" />
          <stop offset=".4" stopColor="#8353ff" stopOpacity=".64" />
          <stop offset=".82" stopColor="#b697ff" />
          <stop offset="1" stopColor="#7b4fe9" />
        </linearGradient>
        <radialGradient id="halo">
          <stop stopColor="#693aed" stopOpacity=".38" />
          <stop offset="1" stopColor="#6330bc" stopOpacity="0" />
        </radialGradient>
      </defs>
      <ellipse cx="381" cy="103" rx="241" ry="110" fill="url(#halo)" />
      {Array.from({ length: 42 }, (_, i) => {
        const t = i / 41;
        return (
          <path
            key={i}
            d={`M 0 ${125 - t * 42} C 110 ${115 + t * 115} 155 ${12 + t * 46} 263 ${78 + t * 70} S 390 ${20 - t * 4} 463 ${39 + t * 85} S 570 ${190 - t * 113} 590 98`}
            fill="none"
            stroke="url(#wire)"
            strokeWidth=".95"
            opacity={0.26 + 0.55 * Math.sin(t * 3.14)}
          />
        );
      })}
      {Array.from({ length: 53 }, (_, i) => (
        <circle
          key={i}
          cx={145 + ((i * 139) % 380)}
          cy={17 + ((i * i * 29) % 140)}
          r={i % 8 === 0 ? 1.4 : 0.68}
          fill="#c9b4ff"
          opacity={0.28 + (i % 6) / 10}
        />
      ))}
    </svg>
  );
}
export function Crystal() {
  return (
    <div className="crystal">
      <svg width="110" height="104" viewBox="0 0 110 104" aria-hidden="true">
        <defs>
          <linearGradient id="face" x2="1" y2="1">
            <stop stopColor="#e1ceff" />
            <stop offset=".45" stopColor="#9973fc" />
            <stop offset="1" stopColor="#6037d2" />
          </linearGradient>
          <linearGradient id="edge">
            <stop stopColor="#9470ef" />
            <stop offset=".5" stopColor="#9b79fa" />
            <stop offset=".51" stopColor="#552ab4" />
            <stop offset="1" stopColor="#7542ea" />
          </linearGradient>
        </defs>
        {[22, 11, 0].map((y, i) => (
          <g
            key={y}
            transform={"translate(0 " + y + ")"}
            opacity={0.45 + i * 0.27}
          >
            <path
              d="M18 40 55 60 92 40V47L55 68 18 47Z"
              fill="url(#edge)"
              stroke="#b798ff"
            />
            <path
              d="M18 40 55 19 92 40 55 61Z"
              fill="url(#face)"
              stroke="#e2d6ff"
              strokeWidth="1.3"
            />
          </g>
        ))}
        <path d="m54 28 4 8 15 3-15 2-4 8-4-8-14-2 14-3Z" fill="white" />
        <path
          d="M88 4 90 12 97 14 90 16 88 24 86 16 79 14 86 12ZM15 58 16 63 21 64 16 65 15 70 14 65 9 64 14 63Z"
          fill="#c2a4ff"
        />
      </svg>
    </div>
  );
}
