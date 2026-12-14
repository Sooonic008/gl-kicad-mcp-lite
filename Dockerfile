FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY gl_kicad_mcp_lite ./gl_kicad_mcp_lite
RUN pip install --no-cache-dir .

# The server starts and lists its tools without KiCad. For DRC, ERC, 3D render and
# footprint search, mount a KiCad 9 or 10 install and set GL_KICAD_BIN to the folder
# that holds kicad-cli.
ENTRYPOINT ["gl-kicad-mcp-lite"]
