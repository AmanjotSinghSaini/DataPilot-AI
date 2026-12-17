
from pathlib import Path

from graph.workflow import build_workflow


app = build_workflow()

graph = app.get_graph()

mermaid_code = graph.draw_mermaid()

Path("architecture.mmd").write_text(
    mermaid_code,
    encoding="utf-8"
)

print("Mermaid architecture saved.")

try:

    image = graph.draw_mermaid_png()

    Path("architecture.png").write_bytes(image)

    print("Architecture image saved successfully!")

except Exception as error:

    print(f"Image generation unavailable: {error}")
    print("You can use the Mermaid source instead.")
