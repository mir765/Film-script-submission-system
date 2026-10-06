# Convert hardcoded hex colors in templates to CSS variables
import os
import re

TEMPLATES_DIR = r"d:\IMCA\SEM 6\project1\pages\templates\pages"

color_map = {
    r'#020617': 'var(--bg-main)',
    r'#0f172a': 'var(--bg-surface)',
    r'#111827': 'var(--bg-main)',
    r'#1e293b': 'var(--bg-surface-elevated)',
    r'#334155': 'var(--bg-surface-elevated)',
    r'#1f2937': 'var(--border-color)',
    
    # Whites / Texts
    r'#f8fafc': 'var(--text-main)',
    r'#ffffff': 'var(--text-main)',
    r'white': 'var(--text-main)',
    r'#e5e7eb': 'var(--text-main)',
    r'#cbd5f5': 'var(--text-muted)',
    r'#cbd5e1': 'var(--text-muted)',
    r'#94a3b8': 'var(--text-muted)',
    r'#475569': 'var(--text-muted)',
    r'#64748b': 'var(--text-muted)',
    
    # Blues / Accents
    r'#38bdf8': 'var(--accent-primary)',
    r'#2563eb': 'var(--accent-secondary)',
    r'#60a5fa': 'var(--accent-primary)',
    r'#a5b4fc': 'var(--accent-primary)',
    r'#1d4ed8': 'var(--accent-secondary)',
    r'#1e40af': 'var(--accent-secondary)',
    
    # Greens/Reds
    r'#22c55e': 'var(--color-success)',
    r'#16a34a': 'var(--color-success)',
    r'#ef4444': 'var(--color-danger)',
}

def process_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content

    # Add {% load static %} if not present
    if '{% load static %}' not in content:
        # insert right after <!DOCTYPE html> or at the very beginning
        if '<!DOCTYPE html>' in content:
            content = content.replace('<!DOCTYPE html>', '{% load static %}\n<!DOCTYPE html>')
        else:
            content = '{% load static %}\n' + content

    # Add <link> to theme.css into <head> if not present
    link_tag = '<link href="{% static \'pages/css/theme.css\' %}" rel="stylesheet">'
    if link_tag not in content and '</head>' in content:
        content = content.replace('</head>', f'    {link_tag}\n</head>')

    # Only replace colors inside <style> blocks to avoid affecting HTML content text
    style_pattern = re.compile(r'<style>(.*?)</style>', re.DOTALL | re.IGNORECASE)
    
    def replacer(match):
        style_content = match.group(1)
        for hex_code, var_name in color_map.items():
            # word boundary for hex/colors to avoid partial replacements like #fffffffff
            # 'white' must have boundaries, hexes need to handle cases
            if hex_code == 'white':
                # Use regex with boundaries for 'white'
                style_content = re.sub(r'\bwhite\b', var_name, style_content, flags=re.IGNORECASE)
            else:
                # Replace exact hex (case insensitive)
                style_content = re.sub(hex_code, var_name, style_content, flags=re.IGNORECASE)
        # Also let's fix typical light gradients to use the variables
        style_content = re.sub(r'linear-gradient\([^)]+\)', lambda m: m.group(0), style_content)
        # ^ Actually the hex replacements within the gradient will already work beautifully!

        return f'<style>{style_content}</style>'

    new_content = style_pattern.sub(replacer, content)

    if new_content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Updated: {os.path.basename(filepath)}")
    else:
        print(f"No changes styling: {os.path.basename(filepath)}")

if __name__ == '__main__':
    count = 0
    for file in os.listdir(TEMPLATES_DIR):
        if file.endswith('.html'):
            process_file(os.path.join(TEMPLATES_DIR, file))
            count += 1
    print(f"Processed {count} HTML files.")
