import os

# Create notifications.html
content = """{% extends "base.html" %}
{% block title %}Notifications - Image Immunizer{% endblock %}
{% block content %}
<div style="padding-top:90px;padding-bottom:60px;min-height:100vh;background:#f0f4ff;">
  <div class="container">
    <div class="row justify-content-center">
      <div class="col-lg-7">
        <h4 style="font-family:sans-serif;font-weight:700;margin-bottom:1.5rem;">
          Notifications
        </h4>
        {% if notifications %}
        <div style="background:#fee2e2;border:1px solid #fca5a5;border-radius:16px;padding:1.25rem;margin-bottom:1.5rem;">
          <strong style="color:#991b1b;">Tamper Alerts!</strong>
          <p style="color:#7f1d1d;margin:.3rem 0 0;font-size:.88rem;">
            Someone tried to tamper your images. They have been auto-recovered.
          </p>
        </div>
        {% for notif in notifications %}
        <div style="background:#fff;border:1px solid #fecaca;border-left:4px solid #ef4444;border-radius:14px;padding:1rem 1.25rem;margin-bottom:.75rem;">
          <strong style="color:#991b1b;">Tamper Attack Detected!</strong><br>
          <div style="background:#fff5f5;border-radius:8px;padding:.6rem;margin-top:.4rem;font-size:.85rem;">
            {{ notif.message }}
          </div>
          <div style="margin-top:.5rem;font-size:.83rem;color:#065f46;background:#d1fae5;border-radius:8px;padding:.4rem .8rem;display:inline-block;">
            Image recovered automatically by INN Backward Pass + RLE
          </div>
          <div style="font-size:.78rem;color:#64748b;margin-top:.4rem;">
            {{ notif.timestamp.strftime("%d %b %Y") }}
          </div>
        </div>
        {% endfor %}
        {% else %}
        <div style="text-align:center;padding:4rem;background:#fff;border-radius:18px;border:2px dashed #e2e8f0;">
          <div style="font-size:3rem;">shield</div>
          <h5 style="font-weight:700;margin:1rem 0 .5rem;">All Clear!</h5>
          <p style="color:#64748b;">No tamper alerts. Your images are safe!</p>
        </div>
        {% endif %}
      </div>
    </div>
  </div>
</div>
{% endblock %}"""

with open(os.path.join('templates', 'notifications.html'), 'w', encoding='utf-8') as f:
    f.write(content)

print("notifications.html created successfully!")

# Verify it exists
if os.path.exists(os.path.join('templates', 'notifications.html')):
    print("File verified in templates folder!")
else:
    print("ERROR: File not found!")