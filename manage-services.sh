#!/bin/bash
# Federation Adapter Service Manager
# Manages all federation adapters as systemd user services

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICES=("claude-federation" "openclaw-federation" "hermes-federation")

show_help() {
    cat << EOF
Federation Adapter Service Manager

Usage: $0 {start|stop|restart|status|enable|disable|logs|setup}

Commands:
    start     - Start all federation adapters
    stop      - Stop all federation adapters
    restart   - Restart all federation adapters
    status    - Show status of all services
    enable    - Enable services to start on boot
    disable   - Disable services from starting on boot
    logs      - Show recent logs (use -f to follow)
    setup     - Initial setup: reload systemd and start services

Examples:
    $0 start
    $0 status
    $0 logs -f
    $0 setup
EOF
}

reload_systemd() {
    echo "Reloading systemd user daemon..."
    systemctl --user daemon-reload
}

start_services() {
    echo "Starting federation adapters..."
    for service in "${SERVICES[@]}"; do
        systemctl --user start "${service}.service" 2>/dev/null || echo "  ${service}: already running or failed"
    done
    echo "✅ Services started"
    sleep 1
    show_status
}

stop_services() {
    echo "Stopping federation adapters..."
    for service in "${SERVICES[@]}"; do
        systemctl --user stop "${service}.service" 2>/dev/null || true
    done
    echo "✅ Services stopped"
}

restart_services() {
    echo "Restarting federation adapters..."
    for service in "${SERVICES[@]}"; do
        systemctl --user restart "${service}.service" 2>/dev/null || echo "  ${service}: failed to restart"
    done
    echo "✅ Services restarted"
    sleep 1
    show_status
}

show_status() {
    echo ""
    echo "=== Federation Adapter Status ==="
    echo ""

    for service in "${SERVICES[@]}"; do
        echo "--- ${service} ---"
        systemctl --user status "${service}.service" --no-pager 2>/dev/null || echo "  Not running"
        echo ""
    done

    echo "To view logs: $0 logs"
}

enable_services() {
    echo "Enabling federation adapters to start on boot..."
    for service in "${SERVICES[@]}"; do
        systemctl --user enable "${service}.service" 2>/dev/null || echo "  ${service}: already enabled"
    done
    echo "✅ Services enabled"
}

disable_services() {
    echo "Disabling federation adapters from starting on boot..."
    for service in "${SERVICES[@]}"; do
        systemctl --user disable "${service}.service" 2>/dev/null || true
    done
    echo "✅ Services disabled"
}

show_logs() {
    local follow=""
    if [[ "$1" == "-f" ]]; then
        follow="-f"
    fi

    for service in "${SERVICES[@]}"; do
        echo "=== Recent Logs (${service}) ==="
        journalctl --user -u "${service}.service" -n 30 ${follow} 2>/dev/null || echo "  No logs available"
        echo ""
    done
}

setup_services() {
    echo "Setting up federation services..."
    reload_systemd
    enable_services
    start_services
    echo ""
    echo "✅ Setup complete! Services are running and enabled."
}

# Main command dispatcher
case "${1:-}" in
    start)
        start_services
        ;;
    stop)
        stop_services
        ;;
    restart)
        restart_services
        ;;
    status)
        show_status
        ;;
    enable)
        enable_services
        ;;
    disable)
        disable_services
        ;;
    logs)
        show_logs "$2"
        ;;
    setup)
        setup_services
        ;;
    *)
        show_help
        exit 1
        ;;
esac
