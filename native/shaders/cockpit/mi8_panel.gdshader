shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Physically-based Mil Mi-8MTV-5 instrument panel shader for SubViewport panel quads
// (main dashboard pn8_vp, center console cn8_vp, overhead panel oh8_vp).
// Explicit linear-space classification after source_color sRGB -> linear decode:
//   - Dial wells & recessed switch troughs (#030405..#0d0f12 -> maxc_lin < 0.0055): flat dark well
//   - Matte-black krinkle subplates (#1a1d21 -> maxc_lin in [0.009, 0.026]): krinkle bump & ~0.72 roughness
//   - Weathered #2b7f7c Soviet emerald-turquoise structural frame: enamel ~0.56 roughness
//   - Crisp white/cyan markings, ticks, needles & active annunciators (maxc_lin > 0.14, non-teal): crimson night backlighting

uniform sampler2D panel_tex : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D grain_tex : filter_linear_mipmap, repeat_enable;
uniform vec2 grain_scale = vec2(26.0, 14.0);
uniform float grain_strength = 0.55;
uniform float base_roughness = 0.64;
uniform float base_metallic = 0.14;
uniform float top_shadow = 0.36;
uniform float edge_ao = 0.18;
uniform float emission_base = 0.22;
uniform float backlight_energy = 0.0;
uniform vec3 backlight_tint : source_color = vec3(0.95, 0.96, 1.0);
uniform float night_red_energy = 0.0;
uniform vec3 night_red_tint : source_color = vec3(0.95, 0.05, 0.03);

void fragment() {
	// source_color decodes SubViewport texture from sRGB into linear RGB
	vec4 tex = texture(panel_tex, UV);
	vec3 col = tex.rgb;

	float maxc_lin = max(col.r, max(col.g, col.b));
	float minc_lin = min(col.r, min(col.g, col.b));
	float sat = (maxc_lin - minc_lin) / max(maxc_lin, 0.0005);

	// 1. Linear-space region masks
	// Dial wells & recessed troughs (maxc_lin < 0.0055)
	float well_mask = 1.0 - smoothstep(0.0025, 0.0058, maxc_lin);

	// Soviet #2b7f7c / #3a666a emerald-turquoise painted frame (green & blue >> red in linear space)
	float g_over_r = step(col.r * 1.45, col.g) * smoothstep(col.r * 1.32, col.r * 1.62 + 0.0001, col.g);
	float b_over_r = step(col.r * 1.45, col.b) * smoothstep(col.r * 1.32, col.r * 1.62 + 0.0001, col.b);
	float teal_mask = clamp(g_over_r * b_over_r * smoothstep(0.008, 0.024, maxc_lin) * (1.0 - smoothstep(0.32, 0.48, maxc_lin)), 0.0, 1.0);

	// Matte-black krinkle subplates (#1a1d21 -> maxc_lin in [0.009, 0.026])
	float krinkle_mask = smoothstep(0.0065, 0.010, maxc_lin) * (1.0 - smoothstep(0.024, 0.038, maxc_lin)) * (1.0 - teal_mask);

	// Crisp white/luminous markings, ticks, needles & active colored annunciators
	float lit_mask = smoothstep(0.14, 0.24, maxc_lin) * (1.0 - teal_mask);

	// Painted surface mask: full on krinkle & teal, zero inside dial wells, reduced on markings
	float paint_mask = clamp((1.0 - well_mask) * (1.0 - lit_mask * 0.72), 0.0, 1.0);

	// 2. Micro-krinkle / hammered-enamel normal map from seamless grain_tex
	vec2 guv = UV * grain_scale;
	float h0 = texture(grain_tex, guv).r;
	float hx = texture(grain_tex, guv + vec2(0.004, 0.0)).r;
	float hy = texture(grain_tex, guv + vec2(0.0, 0.004)).r;

	float bump_weight = clamp(krinkle_mask * 1.05 + teal_mask * 0.52 + paint_mask * 0.35 * (1.0 - krinkle_mask - teal_mask), 0.0, 1.1) * (1.0 - well_mask);
	vec3 n_detail = normalize(vec3(
		(h0 - hx) * grain_strength * 7.2 * bump_weight,
		(h0 - hy) * grain_strength * 7.2 * bump_weight,
		1.0
	));
	NORMAL_MAP = n_detail * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = clamp(0.92 * bump_weight, 0.0, 1.0);

	// 3. Glare-shield overhang shadow + perimeter housing contact AO
	float top_ao = mix(1.0 - top_shadow, 1.0, smoothstep(0.0, 0.22, UV.y));
	float sx = min(UV.x, 1.0 - UV.x);
	float sy = min(UV.y, 1.0 - UV.y);
	float border_ao = mix(1.0 - edge_ao, 1.0, smoothstep(0.0, 0.055, min(sx, sy)));
	float ao = top_ao * border_ao;

	// Subtle tonal patina across painted metal without muddying white stencils or dark wells
	float micro = (h0 - 0.5) * 0.055 * (teal_mask * 0.9 + krinkle_mask * 0.45);
	vec3 shaded_col = clamp(col + vec3(micro), vec3(0.0), vec3(1.0)) * mix(1.0, ao, paint_mask * 0.85 + 0.15);

	// 4. Per-zone PBR roughness & metallic
	float rough_krinkle = 0.72 + (h0 - 0.5) * 0.08;
	float rough_teal = 0.56 + (h0 - 0.5) * 0.07;
	float rough_well = 0.42;
	float target_rough = mix(base_roughness, rough_krinkle, krinkle_mask);
	target_rough = mix(target_rough, rough_teal, teal_mask);
	target_rough = mix(target_rough, rough_well, well_mask);

	float target_metal = mix(base_metallic, 0.08, krinkle_mask);
	target_metal = mix(target_metal, 0.18, teal_mask);
	target_metal *= (1.0 - well_mask);

	float ndv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fres = pow(1.0 - ndv, 4.0);

	ALBEDO = shaded_col;
	ROUGHNESS = clamp(target_rough - fres * 0.04, 0.18, 0.94);
	METALLIC = clamp(target_metal, 0.0, 0.45);
	SPECULAR = mix(0.36, 0.46, teal_mask) * (1.0 - well_mask * 0.35);
	AO = ao;

	// 5. Crisp daytime readability + zero-floor crimson-red night backlighting (< 0.85 peak linear emission)
	float eff_energy = max(night_red_energy, backlight_energy);
	vec3 eff_tint = (night_red_energy >= backlight_energy && night_red_energy > 0.001) ? night_red_tint : backlight_tint;

	vec3 tinted_lit = mix(col * eff_tint, col, clamp(sat * 0.78, 0.0, 0.85));
	float night_k = clamp(night_red_energy * 2.0, 0.0, 1.0);
	vec3 em_day = col * (emission_base * (1.0 - night_k * 0.90) * (0.04 + 1.05 * lit_mask));
	vec3 em_night = tinted_lit * eff_energy * (0.95 * lit_mask);

	EMISSION = em_day + em_night;
}
