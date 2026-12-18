shader_type sky;
// Sky: Rayleigh/Mie scattering, realistic sun disk with limb darkening,
// crisp starfield, and drifting sunlit cumulus clouds.
// Uses built-in TIME in the visible pass (zero uniform churn -> no continuous radiance cubemap re-baking!).

uniform float rayleigh = 1.3;
uniform vec4 rayleigh_color : source_color = vec4(0.28, 0.40, 0.62, 1.0);
uniform float mie = 0.004;
uniform float mie_eccentricity = 0.84;
uniform vec4 mie_color : source_color = vec4(0.72, 0.76, 0.84, 1.0);
uniform float turbidity = 3.2;
uniform float sun_disk_scale = 1.0;
uniform vec4 ground_color : source_color = vec4(0.11, 0.12, 0.11, 1.0);
uniform float exposure = 0.92;
uniform sampler2D night_sky : filter_linear, source_color, hint_default_black;
uniform float night_k = 0.0;

uniform sampler2D cloud_noise : filter_linear_mipmap, repeat_enable;
uniform sampler2D cloud_cell : filter_linear_mipmap, repeat_enable;
uniform float sun_e = 1.0;
uniform float coverage = 0.40;
uniform float cloud_h = 1900.0;
uniform vec2 wind = vec2(4.5, 2.2);
uniform vec3 cloud_lit = vec3(1.0);
uniform vec3 cloud_shade = vec3(0.45, 0.5, 0.6);
uniform float cloud_time = 0.0;

const vec3 UP = vec3(0.0, 1.0, 0.0);
const float rayleigh_zenith_size = 8.4e3;
const float mie_zenith_size = 1.25e3;

float hg(float c, float g) {
	return 0.0795774715459 * (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * c, 1.5);
}

float cdens(vec2 p, int oct) {
	float n = texture(cloud_noise, p * 0.000048).r * 0.55;
	n += (1.0 - texture(cloud_cell, p * 0.00015 + vec2(0.31, 0.17)).r) * 0.30;
	if (oct > 2) {
		n += (1.0 - texture(cloud_cell, p * 0.00052 + vec2(0.71, 0.43)).r) * 0.10;
		n += texture(cloud_noise, p * 0.0015 + vec2(0.13, 0.91)).r * 0.05;
	} else {
		n += 0.075;
	}
	float c0 = 1.0 - coverage;
	return smoothstep(c0, c0 + 0.22, n);
}

void sky() {
	vec3 sd = normalize(LIGHT0_DIRECTION);
	float cos_theta = dot(EYEDIR, sd);
	vec3 color = vec3(0.0);
	float sun_energy = 0.0;
	vec3 extinction = vec3(1.0);
	if (LIGHT0_ENABLED) {
		float zenith_angle = clamp(dot(UP, sd), -1.0, 1.0);
		sun_energy = max(0.0, 1.0 - exp(-((PI * 0.5) - acos(max(zenith_angle, 0.0)) + 0.12))) * sun_e;
		float sun_fade = 1.0 - clamp(1.0 - exp(sd.y), 0.0, 1.0);
		float rc = rayleigh - (1.0 - sun_fade);
		vec3 rb = rc * rayleigh_color.rgb * 0.0001;
		vec3 mb = turbidity * mie * mie_color.rgb * 0.000434;
		float zenith = acos(max(0.0, dot(UP, EYEDIR)));
		float om = 1.0 / (cos(zenith) + 0.15 * pow(93.885 - degrees(zenith), -1.253));
		extinction = exp(-(rb * rayleigh_zenith_size * om + mb * mie_zenith_size * om));
		float rp = (3.0 / (16.0 * PI)) * (1.0 + pow(cos_theta * 0.5 + 0.5, 2.0));
		vec3 brt = rb * rp;
		vec3 bmt = mb * hg(cos_theta, mie_eccentricity);
		vec3 lin = pow(sun_energy * ((brt + bmt) / (rb + mb)) * (1.0 - extinction), vec3(1.5));
		lin *= mix(vec3(1.0), pow(sun_energy * ((brt + bmt) / (rb + mb)) * extinction, vec3(0.5)), clamp(pow(1.0 - zenith_angle, 5.0), 0.0, 1.0));
		lin *= mix(ground_color.rgb, vec3(1.0), smoothstep(-0.1, 0.1, EYEDIR.y));
		float ca = cos(LIGHT0_SIZE * sun_disk_scale);
		float r = clamp((1.0 - cos_theta) / max(1.0 - ca, 1e-6), 0.0, 1.0);
		float disk = (1.0 - smoothstep(0.85, 1.0, r)) * (0.6 + 0.4 * sqrt(max(0.0, 1.0 - r * r)));
		vec3 l0 = AT_CUBEMAP_PASS ? vec3(0.0) : sun_energy * extinction * disk * LIGHT0_COLOR * 16.0;
		color = pow(lin, vec3(1.0 / (1.2 + 1.2 * sun_fade))) + l0;
	}
	// Subtle dark-blue night horizon airglow + crisp starfield
	vec3 airglow = mix(vec3(0.012, 0.018, 0.032), vec3(0.004, 0.007, 0.014), smoothstep(0.0, 0.45, max(EYEDIR.y, 0.0)));
	color += airglow * night_k * smoothstep(-0.08, 0.04, EYEDIR.y);
	if (!AT_CUBEMAP_PASS && night_k > 0.01) {
		vec3 stars = texture(night_sky, SKY_COORDS).rgb * night_k * 0.85 * smoothstep(0.02, 0.22, EYEDIR.y);
		color += stars;
	}

	// Cloud layer: live TIME in visible pass, static cloud_time in cubemap pass
	if (EYEDIR.y > 0.005) {
		float ct = AT_CUBEMAP_PASS ? cloud_time : TIME;
		vec2 p = EYEDIR.xz / EYEDIR.y * cloud_h + wind * ct;
		int oct = (AT_CUBEMAP_PASS || EYEDIR.y < 0.14) ? 2 : 4;
		float d = cdens(p, oct);
		if (d > 0.002) {
			vec2 so = sd.xz / max(sd.y, 0.08);
			so = normalize(so + 1e-5) * min(length(so), 3.0) * 140.0;
			float d1 = cdens(p + so * 0.5, 2);
			float d2 = (AT_CUBEMAP_PASS || d < 0.18) ? d1 : cdens(p + so, 2);
			float lt = exp(-(d1 + d2) * 1.55);
			float ph = 0.55 + 2.0 * hg(cos_theta, 0.62) + 0.3 * hg(cos_theta, -0.2);
			float edge = 1.0 - smoothstep(0.0, 0.55, d);
			vec3 c = cloud_shade * (0.76 + 0.32 * (1.0 - d)) + cloud_lit * (lt * 0.88 + edge * 0.32) * ph * 0.52;
			float far = EYEDIR.y;
			float fade = smoothstep(0.0, 0.16, far);
			c = mix(color, c, 0.32 + 0.68 * smoothstep(0.0, 0.26, far));
			float a = clamp(d * 1.2, 0.0, 1.0) * fade;
			color = mix(color, c, a);
		}
	}
	COLOR = color * exposure;
}
