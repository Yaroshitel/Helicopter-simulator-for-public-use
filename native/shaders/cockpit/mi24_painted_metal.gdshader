shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Soviet Mi-24 Hind weathered emerald-turquoise (#2b7f7c) painted metal PBR shader.
// Features smooth triplanar micro-enamel grain normal mapping (zero dFdx/dFdy derivatives),
// blotchy paint patina, bare brushed-aluminum edge wear/chipped paint, cockpit bounce lift,
// and optional subtle crimson-red night bounce illumination.

uniform vec3 base_color : source_color = vec3(0.169, 0.498, 0.486);
uniform vec3 worn_color : source_color = vec3(0.114, 0.341, 0.333);
uniform vec3 chip_color : source_color = vec3(0.62, 0.65, 0.67);
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform float uv_scale = 12.0;
uniform float normal_strength = 1.15;
uniform float roughness_val = 0.58;
uniform float metallic_val = 0.20;
uniform float wear_amount = 0.35;
uniform float bounce_lift = 0.03;
uniform float night_red_energy = 0.0;
uniform vec3 night_red_tint : source_color = vec3(1.0, 0.20, 0.10);

varying vec3 v_pos;
varying vec3 v_nrm;

float sample_tri(vec3 p, vec3 w, float scale) {
	float x = texture(noise_tex, p.zy * scale).r;
	float y = texture(noise_tex, p.xz * scale).r;
	float z = texture(noise_tex, p.xy * scale).r;
	return x * w.x + y * w.y + z * w.z;
}

void vertex() {
	v_pos = VERTEX;
	v_nrm = NORMAL;
}

void fragment() {
	vec3 nrm = normalize(v_nrm);
	vec3 an = abs(nrm);
	vec3 w = an / max(an.x + an.y + an.z, 0.001);

	// Fine micro-enamel grain + finite-difference triplanar normal perturbation (no dFdx/dFdy!)
	float fine_sc = uv_scale * 2.2;
	float n0 = sample_tri(v_pos, w, fine_sc);
	float eps = 0.0035;
	float nx = sample_tri(v_pos + vec3(eps, 0.0, 0.0), w, fine_sc);
	float ny = sample_tri(v_pos + vec3(0.0, eps, 0.0), w, fine_sc);
	float nz = sample_tri(v_pos + vec3(0.0, 0.0, eps), w, fine_sc);

	// Macro patina blotches & grime variation across painted panels/ribs
	float patina_a = sample_tri(v_pos + vec3(1.37, 0.53, 2.11), w, uv_scale * 0.38);
	float patina_b = sample_tri(v_pos * 1.7 + vec3(0.21, 3.07, 0.89), w, uv_scale * 0.85);
	float patina = clamp(mix(patina_a, patina_b, 0.42), 0.0, 1.0);

	// Edge-wear & chipped bare-aluminum mask derived from high-contrast noise + surface orientation
	float wear_hi = sample_tri(v_pos + vec3(4.12, 1.79, 0.33), w, uv_scale * 1.35);
	float wear_detail = sample_tri(v_pos * 2.9 + vec3(0.71, 2.43, 1.19), w, uv_scale * 2.60);
	float edge_bias = smoothstep(0.20, 0.92, 1.0 - max(an.x, max(an.y, an.z))) * 0.24
	                + smoothstep(0.35, 0.95, abs(nrm.x) + abs(nrm.z)) * 0.08;
	float wear_field = wear_hi * 0.65 + wear_detail * 0.35 + edge_bias;
	float chip_thresh = mix(0.92, 0.62, clamp(wear_amount, 0.0, 1.0));
	float chip_mask = smoothstep(chip_thresh, chip_thresh + 0.09, wear_field) * step(0.01, wear_amount);

	// Brushed directional micro-streaks on exposed bare aluminum chips
	float brush = sin((v_pos.x * 240.0 + v_pos.z * 170.0) + n0 * 2.5) * 0.5 + 0.5;
	vec3 bare_metal = chip_color * mix(0.86, 1.08, brush);

	// Paint tone: weathered turquoise with darkened patina & subtle grime in downward/recessed faces
	float recess_patina = smoothstep(0.22, 0.78, patina) * 0.75 + (1.0 - clamp(nrm.y * 0.5 + 0.5, 0.0, 1.0)) * 0.25;
	vec3 enamel_col = mix(base_color, worn_color, clamp(recess_patina, 0.0, 0.88));
	enamel_col *= 0.92 + 0.16 * n0;

	vec3 col = mix(enamel_col, bare_metal, chip_mask);

	// Smooth micro-enamel grain normal map (reduced slightly on polished bare aluminum chips)
	float n_scale = mix(normal_strength, normal_strength * 0.35, chip_mask);
	vec3 grad = vec3((n0 - nx) * 4.5, (n0 - ny) * 4.5, 1.0);
	grad.xy *= n_scale;
	// Subtle vertical/horizontal bump contribution from Z axis
	grad.x += (n0 - nz) * 1.8 * n_scale;
	vec3 nm = normalize(grad);
	NORMAL_MAP = nm * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = clamp(normal_strength * 0.45, 0.0, 1.2);

	float ndv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fres = pow(1.0 - ndv, 3.2);
	float up_k = clamp(nrm.y * 0.5 + 0.5, 0.0, 1.0);

	ALBEDO = clamp(col, vec3(0.015), vec3(1.0));
	ROUGHNESS = clamp(mix(roughness_val + (n0 - 0.5) * 0.10, 0.28 + (brush - 0.5) * 0.08, chip_mask) - fres * 0.05, 0.12, 0.95);
	METALLIC = clamp(mix(metallic_val, 0.78, chip_mask), 0.0, 0.95);
	SPECULAR = mix(0.48, 0.82, chip_mask);

	float red_bounce = clamp(night_red_energy, 0.0, 0.04);
	vec3 lift = col * bounce_lift * (0.35 + 0.65 * up_k);
	vec3 night_glow = col * night_red_tint * red_bounce * (0.55 + 0.45 * up_k);
	EMISSION = lift + night_glow;
}
