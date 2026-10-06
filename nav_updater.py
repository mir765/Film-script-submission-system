# Bulk update global navigation bar in template files
import os
import re

templates = [
    'categories.html', 'casestudies.html', 'guidelines.html', 
    'timeline.html', 'selfcheck.html', 'search.html'
]
base_dir = r'd:/IMCA/SEM 6/project1/pages/templates/pages'

nav_template = """<nav class="site-nav">
  <a href="/categories/">Certification</a>
  <a href="/guidelines/">Guidelines</a>
  <a href="/casestudies/">Case Studies</a>
  {% if user.is_authenticated %}
      {% if user.role == 'user' or user.role == 'actor' or user.role == 'admin' %}
          <a href="{% url 'my_meetings' %}" style="margin-right: 5px;">My Meetings</a>
      {% endif %}
      {% if user.role == 'user' %}
          <a href="{% url 'user_dashboard' %}" class="nav-admin" style="background:#10b981; color:white; border-color:#10b981;">Submit Script</a>
      {% elif user.role == 'producer' %}
          <a href="{% url 'producer_dashboard' %}" class="nav-admin" style="background:#2563eb; color:white; border-color:#2563eb;">Producer Dashboard</a>
      {% elif user.role == 'actor' %}
          <a href="{% url 'actor_dashboard' %}" class="nav-admin" style="background:#8b5cf6; color:white; border-color:#8b5cf6;">Actor Dashboard</a>
      {% else %}
          <a href="{% url 'admin_dashboard' %}" class="nav-admin">Admin Dashboard</a>
      {% endif %}
      <a href="{% url 'logout' %}" class="nav-admin" style="margin-left: 10px;">Logout</a>
  {% else %}
      <a href="{% url 'unified_login' %}" class="nav-admin">Login</a>
  {% endif %}
</nav>"""

for t in templates:
    fpath = os.path.join(base_dir, t)
    if not os.path.exists(fpath):
        continue
    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Replace block from <nav class="site-nav"... to </nav>
    new_content = re.sub(r'<nav class="site-nav"[\s\S]*?</nav>', nav_template, content)
    
    with open(fpath, 'w', encoding='utf-8') as f:
        f.write(new_content)
    print(f'Updated {t}')
