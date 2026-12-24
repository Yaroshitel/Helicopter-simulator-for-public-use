shader_type spatial;
// Valley ground. Computed per pixel from baked macro maps (biome colour, material mask, height)
// plus seamless reference-derived PBR albedo/normal textures (meadow, forest, gravel, tri-planar rock)
// with anti-tiling rotated blending and distance-faded micro-detail.
render_mode cull_back;

uniform sampler2D color_map : filter_linear, repeat_disable;
uniform sampler2D mask_map : filter_linear, repeat_disable;     // R field, G forest floor, B gravel bank, A snow
uniform sampler2D height_map : filter_linear, repeat_disable;   // metres (RF)
uniform sampler2D noise_a : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise_b : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D detail_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;

uniform sampler2D meadow_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D meadow_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D forest_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D forest_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;

uniform float TS = 9000.0;
uniform float TN = 600.0;
uniform float detail_k = 1.0;   // graphics quality: 0.5 low … 1 high

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec2 muv(vec2 xz) {
	return (xz + TS * 0.5) / TS * (TN / (TN + 1.0)) + 0.5 / (TN + 1.0);
}

float h21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

// two rotated, differently scaled samples blended by slow macro noise: hides texture repeat
float nmix(sampler2D t, vec2 p, float sc, float macro) {
	const mat2 R = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	float a = texture(t, p / sc).r;
	float b = texture(t, R * p / (sc * 1.37) + 0.37).r;
	return mix(a, b, smoothstep(0.3, 0.7, macro));
}

vec3 nmix3(sampler2D t, vec2 p, float sc, float macro) {
	const mat2 R = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	vec3 a = texture(t, p / sc).rgb;
	vec3 b = texture(t, R * p / (sc * 1.37) + 0.37).rgb;
	return mix(a, b, smoothstep(0.3, 0.7, macro));
}

vec2 nmix_nrm(sampler2D t, vec2 p, float sc, float macro) {
	const mat2 R = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	vec2 a = texture(t, p / sc).rg * 2.0 - 1.0;
	vec2 b = texture(t, R * p / (sc * 1.37) + 0.37).rg * 2.0 - 1.0;
	return mix(a, b, smoothstep(0.3, 0.7, macro));
}

void fragment() {
	vec2 uv = muv(wpos.xz);
	float tx = 1.0 / (TN + 1.0);
	float st = TS / TN;
	float hL = texture(height_map, uv - vec2(tx, 0.0)).r;
	float hR = texture(height_map, uv + vec2(tx, 0.0)).r;
	float hD = texture(height_map, uv - vec2(0.0, tx)).r;
	float hU = texture(height_map, uv + vec2(0.0, tx)).r;
	vec3 N = normalize(vec3(hL - hR, 2.0 * st, hD - hU));
	float dist = length(wpos - CAMERA_POSITION_WORLD);
	float near_k = (1.0 - smoothstep(60.0, 900.0, dist)) * detail_k;
	float mid_k = 1.0 - smoothstep(900.0, 4500.0, dist);

	vec3 base = texture(color_map, uv).rgb;
	float bl = dot(base, vec3(0.3, 0.59, 0.11));
	base = max(mix(vec3(bl), base, 0.92), vec3(0.0)) * vec3(0.5, 0.5, 0.42);
	vec4 m = texture(mask_map, uv);
	vec2 p = wpos.xz;

	float macro = texture(noise_b, p / 410.0).r;
	float big = texture(noise_b, p / 97.0 + 0.21).r;
	float mid = nmix(noise_a, p, 9.0, macro);
	float fine = near_k > 0.01 ? nmix(noise_a, p, 1.7, big) : 0.5;
	float micro_k = near_k * (1.0 - smoothstep(8.0, 60.0, dist));

	// ---- grass / meadow (PBR meadow texture modulated by macro valley biome)
	vec3 m_alb = mid_k > 0.01 ? nmix3(meadow_alb, p, 12.0, macro) : vec3(0.38, 0.45, 0.23);
	vec3 m_norm = m_alb / max(dot(m_alb, vec3(0.3, 0.59, 0.11)), 0.18);
	vec3 g = mix(base, base * mix(vec3(1.0), m_norm, 0.68), mid_k);
	g *= mix(1.0, 0.84 + 0.32 * big, mid_k);
	g *= mix(1.0, 0.84 + 0.32 * mid, mid_k * 0.85);
	g = mix(g, g * vec3(1.14, 1.04, 0.78), smoothstep(0.55, 0.8, macro) * 0.35 * mid_k);
	g = mix(g, g * vec3(0.80, 0.90, 0.80), smoothstep(0.55, 0.8, mid) * 0.42);
	g *= mix(1.0, 0.82 + 0.36 * fine, near_k);
	float rough = 0.92;
	vec2 biome_n = near_k > 0.01 ? nmix_nrm(meadow_nrm, p, 12.0, macro) : vec2(0.0);

	// ---- fields: furrows along each field's own direction, grassy margins and farm tracks between fields
	float fw = m.r;
	if (fw > 0.01) {
		vec2 fu = vec2((p.x + p.y * 0.3) / 90.0, (p.y - p.x * 0.2) / 130.0);
		vec2 cell = floor(fu);
		float hh = h21(cell);
		float ang = hh * 3.1416 + (h21(cell + 7.1) > 0.5 ? 0.0 : 1.5708);
		vec2 dir = vec2(cos(ang), sin(ang));
		float row = dot(p, dir) / (1.4 + hh * 0.8);
		float fadeF = 1.0 - smoothstep(0.0, 1.0, fwidth(row) * 1.5);
		float fur = sin(row * 6.2832);
		vec3 fc = g * (1.0 + fur * 0.14 * fadeF);
		fc = mix(fc, fc * vec3(1.06, 0.95, 0.85), smoothstep(0.4, 0.9, fur) * fadeF * 0.4 * float(hh > 0.6));
		vec2 e = min(fract(fu), 1.0 - fract(fu)) * vec2(90.0, 130.0);
		float edge = min(e.x, e.y);
		float marg = 1.0 - smoothstep(1.2, 3.2, edge);
		vec3 margc = mix(vec3(0.14, 0.2, 0.07), vec3(0.3, 0.26, 0.17), step(0.72, h21(cell + 3.3)));
		fc = mix(fc, margc * (0.8 + 0.4 * mid), marg * 0.85);
		g = mix(g, fc, fw);
	}

	// ---- forest floor: dark pine-needle humus & moss PBR
	if (m.g > 0.01) {
		vec3 falb = mid_k > 0.01 ? nmix3(forest_alb, p, 9.0, macro) : vec3(0.14, 0.16, 0.09);
		vec3 forest = falb * 0.55 * (0.82 + 0.36 * fine);
		g = mix(g, forest, m.g * 0.72);
		if (near_k > 0.01) {
			biome_n = mix(biome_n, nmix_nrm(forest_nrm, p, 9.0, macro), m.g * 0.72);
		}
	}

	// ---- gravel / cobble banks along the river and the lake
	float sw = 0.0;
	if (m.b > 0.1) {
		vec3 galb = mid_k > 0.01 ? nmix3(gravel_alb, p, 7.0, macro) : vec3(0.40, 0.37, 0.31);
		vec3 sand = galb * (0.86 + 0.28 * fine);
		sw = smoothstep(0.15, 0.7, m.b);
		g = mix(g, sand, sw);
		if (near_k > 0.01) {
			biome_n = mix(biome_n, nmix_nrm(gravel_nrm, p, 7.0, macro), sw);
		}
	}
	float wet = 1.0 - smoothstep(-2.6, -1.2, wpos.y);
	g *= 1.0 - wet * 0.35;
	rough = mix(rough, 0.55, wet);

	// ---- exposed stratified rock on steep slopes (tri-planar PBR projection)
	float slope = 1.0 - N.y;
	float rk = 0.0;
	if (slope > 0.12 && m.a < 0.99) {
		vec3 bw = pow(abs(N), vec3(4.0));
		bw /= max(bw.x + bw.y + bw.z, 1e-4);
		vec3 r_alb = texture(rock_alb, wpos.zy / 14.0).rgb * bw.x
			+ texture(rock_alb, wpos.xz / 14.0).rgb * bw.y
			+ texture(rock_alb, wpos.xy / 14.0).rgb * bw.z;
		float rn = texture(noise_a, wpos.zy / 6.0).r * bw.x
			+ texture(noise_a, wpos.xz / 6.0).r * bw.y
			+ texture(noise_a, wpos.xy / 6.0).r * bw.z;
		float strata = sin(wpos.y * 1.25 + rn * 4.5) * 0.5 + 0.5;
		vec3 rock = r_alb * (0.82 + 0.28 * strata);
		rk = smoothstep(0.20, 0.34, slope + (mid - 0.5) * 0.12);
		g = mix(g, rock, rk * (1.0 - m.a));
		rough = mix(rough, 0.82, rk);
		if (near_k > 0.01) {
			vec2 r_nrm = (texture(rock_nrm, wpos.zy / 14.0).rg * 2.0 - 1.0) * bw.x
				+ (texture(rock_nrm, wpos.xz / 14.0).rg * 2.0 - 1.0) * bw.y
				+ (texture(rock_nrm, wpos.xy / 14.0).rg * 2.0 - 1.0) * bw.z;
			biome_n = mix(biome_n, r_nrm * 1.35, rk * (1.0 - m.a));
		}
	}

	// ---- snow on the high tops
	float sn = 0.0;
	if (m.a > 0.05) {
		vec3 snow = vec3(0.86, 0.88, 0.92) * (0.93 + 0.1 * fine);
		sn = smoothstep(0.2, 0.6, m.a + (mid - 0.5) * 0.3);
		g = mix(g, snow, sn);
		rough = mix(rough, 0.45, sn);
	}

	// ---- detail + PBR biome normal blended onto smooth terrain normal
	vec3 nw = N;
	if (near_k > 0.01) {
		vec3 d1 = texture(detail_n, p / 2.3).rgb * 2.0 - 1.0;
		vec3 d2 = texture(detail_n, p / 11.0 + 0.5).rgb * 2.0 - 1.0;
		float ds = near_k * (0.55 + rk * 0.95 + sw * 0.45) * (1.0 - sn * 0.65);
		float bs = near_k * (0.65 + rk * 0.65) * (1.0 - sn * 0.7);
		nw = normalize(vec3(
			N.x + (d1.x * 0.55 + d2.x * 0.45) * ds + biome_n.x * bs,
			N.y,
			N.z + (d1.y * 0.55 + d2.y * 0.45) * ds + biome_n.y * bs
		));
	}
	NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);

	ALBEDO = g;
	ROUGHNESS = rough;
	SPECULAR = 0.35;
	AO = mix(1.0, 0.65 + 0.35 * fine, near_k * (1.0 - sn) * (1.0 - micro_k * 0.15 + 0.15));
	AO_LIGHT_AFFECT = 0.25;
}
