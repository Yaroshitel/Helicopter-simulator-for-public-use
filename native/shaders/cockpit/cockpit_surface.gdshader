shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Physically-based triplanar cockpit interior surface shader for leather seats,
// pebble-grain vinyl glare shields, powder-coated enclosures, woven aviation carpet,
// quilted soundproofing, and aluminum diamond treadplate.

uniform vec4 albedo_color : source_color = vec4(0.18, 0.19, 0.21, 1.0);
uniform vec4 secondary_color : source_color = vec4(0.12, 0.13, 0.15, 1.0);
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform float uv_scale = 8.0;
uniform float normal_strength = 1.4;
uniform float roughness_val = 0.72;
uniform float metallic_val = 0.05;
uniform float sheen_val = 0.14;        // Leather/vinyl grazing highlight
uniform float pattern_mode = 0.0;      // 0 = pebble/crinkle, 1 = diamond treadplate, 2 = quilted/ribbed, 3 = woven carpet
uniform float bounce_lift = 0.035;

varying vec3 v_pos;
varying vec3 v_nrm;

float sample_tri(vec3 p, vec3 w) {
	float x = texture(noise_tex, p.zy * uv_scale).r;
	float y = texture(noise_tex, p.xz * uv_scale).r;
	float z = texture(noise_tex, p.xy * uv_scale).r;
	return x * w.x + y * w.y + z * w.z;
}

void vertex() {
	v_pos = VERTEX;
	v_nrm = NORMAL;
}

void fragment() {
	vec3 an = abs(normalize(v_nrm));
	vec3 w = an / max(an.x + an.y + an.z, 0.001);

	float n0 = sample_tri(v_pos, w);
	float eps = 0.004;
	float nx = sample_tri(v_pos + vec3(eps, 0.0, 0.0), w);
	float ny = sample_tri(v_pos + vec3(0.0, eps, 0.0), w);
	float nz = sample_tri(v_pos + vec3(0.0, 0.0, eps), w);

	float pat = 0.0;
	vec2 p2 = v_pos.xz * uv_scale * 4.0;
	if (pattern_mode > 0.5 && pattern_mode < 1.5) {
		// Aluminum diamond treadplate
		vec2 f = fract(p2) - 0.5;
		float d1 = smoothstep(0.14, 0.04, abs(f.x + f.y)) * smoothstep(0.36, 0.24, abs(f.x - f.y));
		float d2 = smoothstep(0.14, 0.04, abs(f.x - f.y)) * smoothstep(0.36, 0.24, abs(f.x + f.y));
		vec2 cell = floor(p2);
		pat = (mod(cell.x + cell.y, 2.0) < 0.5) ? d1 : d2;
	} else if (pattern_mode >= 1.5 && pattern_mode < 2.5) {
		// Quilted / ribbed aircraft soundproofing or seat stitching
		vec2 q = fract((v_pos.zy + v_pos.xy * 0.5) * uv_scale * 1.4) - 0.5;
		float seam = smoothstep(0.07, 0.0, abs(q.x + q.y)) + smoothstep(0.07, 0.0, abs(q.x - q.y));
		pat = -clamp(seam, 0.0, 1.0) * 0.55;
	} else if (pattern_mode >= 2.5) {
		// Fine woven aviation carpet loops
		float w1 = sin(v_pos.x * 260.0) * sin(v_pos.z * 260.0);
		pat = w1 * 0.22;
	}

	float h = n0 + pat * 0.45;
	vec3 grad = vec3(n0 - nx, n0 - ny, n0 - nz) * normal_strength * 5.0;
	// Subtle procedural normal perturbation
	vec3 nm = normalize(vec3(grad.x + pat * 0.35, grad.y + pat * 0.35, 1.0));
	NORMAL_MAP = nm * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = clamp(normal_strength * 0.45, 0.0, 1.5);

	float ndv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fres = pow(1.0 - ndv, 3.0);
	float up_k = clamp(v_nrm.y * 0.5 + 0.5, 0.0, 1.0);

	vec3 col = mix(secondary_color.rgb, albedo_color.rgb, clamp(h, 0.0, 1.0));
	// Raised treadplate ridges catch metallic highlight
	if (pattern_mode > 0.5 && pattern_mode < 1.5) {
		col = mix(col, albedo_color.rgb * 1.38, pat * 0.75);
	}
	vec3 sheen = mix(col, vec3(0.85, 0.87, 0.90), 0.35) * fres * sheen_val * (0.4 + 0.6 * up_k);

	ALBEDO = clamp(col, vec3(0.02), vec3(1.0));
	ROUGHNESS = clamp(roughness_val + (n0 - 0.5) * 0.18 - pat * 0.22 - fres * 0.08, 0.14, 0.98);
	METALLIC = clamp(metallic_val + (pattern_mode > 0.5 && pattern_mode < 1.5 ? pat * 0.35 : 0.0), 0.0, 0.95);
	SPECULAR = 0.55 + sheen_val * 0.6;
	EMISSION = sheen + col * bounce_lift * (0.4 + 0.6 * up_k);
}
