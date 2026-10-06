# Revert templates CSS variables back to hardcoded hex colors
import os
import re

TEMPLATES_DIR = r"d:\IMCA\SEM 6\project1\pages\templates\pages"

reverse_map = {
    'var(--bg-main)': '#020617',
    'var(--bg-surface)': '#0f172a',
    'var(--bg-surface-elevated)': '#1e293b',
    'var(--border-color)': '#334155',
    'var(--text-main)': '#f8fafc',
    'var(--text-muted)': '#94a3b8',
    'var(--accent-primary)': '#38bdf8',
    'var(--accent-secondary)': '#2563eb',
    'var(--color-success)': '#22c55e',
    'var(--color-danger)': '#ef4444'
}

def unprocess_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content
    style_pattern = re.compile(r'<style>(.*?)</style>', re.DOTALL | re.IGNORECASE)
    
    def replacer(match):
        style_content = match.group(1)
        for var_name, hex_code in reverse_map.items():
            # word boundary doesn't matter for var()
            style_content = style_content.replace(var_name, hex_code)
        return f'<style>{style_content}</style>'

    new_content = style_pattern.sub(replacer, content)

    # Note: {% load static %} and the link tag will stay, which is fine, we want them!
    
    if new_content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Reverted: {os.path.basename(filepath)}")
    else:
        print(f"No changes styling: {os.path.basename(filepath)}")

if __name__ == '__main__':
    for file in os.listdir(TEMPLATES_DIR):
        if file.endswith('.html'):
            unprocess_file(os.path.join(TEMPLATES_DIR, file))
