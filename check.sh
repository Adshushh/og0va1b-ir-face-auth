#!/bin/bash
# Read-only: reports driver state. Takes no pictures and never switches the light on.
for m in ipu-bridge og0ve1b ir-light-lm3643; do
  want=$(modinfo -F srcversion "$m" 2>/dev/null); have=$(cat "/sys/module/${m//-/_}/srcversion" 2>/dev/null)
  if [ -z "$have" ]; then s="not loaded"; elif [ "$want" = "$have" ]; then s="installed version loaded"; else s="older version loaded, restart needed"; fi
  printf '%-16s %s (%s)\n' "$m" "$s" "$(modinfo -n "$m" 2>/dev/null | sed 's#/lib/modules/##')"
done
for d in "infrared:OVTI00AB:00" "light:TXNW3643:01" "color:INT3537:00"; do
  drv=$(readlink "/sys/bus/i2c/devices/i2c-${d#*:}/driver"); printf '%-16s %s\n' "${d%%:*}" "${drv:+driver attached: $(basename "$drv")}${drv:-NOT attached}" | sed 's#\.\./.*##'
done
echo "light level now: $(cat /sys/class/leds/ir_face_light/brightness 2>/dev/null || echo unavailable) of $(cat /sys/class/leds/ir_face_light/max_brightness 2>/dev/null)"
journalctl -k -b --no-pager -o cat | grep -iE 'og0v|ir-light|TXNW3643|OVTI00AB|Connected .* cameras|stream .* (error|time out)' | tail -15
