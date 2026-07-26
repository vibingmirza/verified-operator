FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:99

# Core packages: virtual display, window manager, VNC, browser, python
RUN apt-get update && apt-get install -y \
    xvfb \
    x11vnc \
    fluxbox \
    xdotool \
    wmctrl \
    scrot \
    imagemagick \
    python3 \
    python3-pip \
    wget \
    gnupg \
    fonts-liberation \
    net-tools \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

# Install Chromium (the app the agent will operate)
RUN apt-get update && apt-get install -y chromium-browser && rm -rf /var/lib/apt/lists/*

# noVNC so the browser session can be streamed into a web page
RUN wget -qO- https://github.com/novnc/noVNC/archive/refs/tags/v1.4.0.tar.gz | tar xz -C /opt && \
    mv /opt/noVNC-1.4.0 /opt/noVNC && \
    wget -qO- https://github.com/novnc/websockify/archive/refs/tags/v0.11.0.tar.gz | tar xz -C /opt && \
    mv /opt/websockify-0.11.0 /opt/noVNC/utils/websockify

WORKDIR /app

COPY requirements.txt .
RUN pip3 install --no-cache-dir --break-system-packages -r requirements.txt

COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

EXPOSE 6080 5900 8000

CMD ["/app/start.sh"]
