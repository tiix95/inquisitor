# inquisitor_kernel_boot_id_changed

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand l'hôte a redémarré depuis la capture de la baseline. L'agent lit `/proc/sys/kernel/random/boot_id` et n'en compare que l'empreinte SHA-256 à celle enregistrée dans la baseline, sous la clé `boot_id`. Un redémarrage n'est pas une anomalie en soi, d'où l'absence de drapeau : la série sert à expliquer les autres constats du collecteur, car un reboot remet à zéro le taint, les kprobes et les pins BPF. La série n'est émise qu'une fois la baseline capturée.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est contextuelle, et se lit avec `inquisitor_kernel_uptime_seconds` : un identifiant de boot changé avec un uptime court situe le redémarrage dans le temps, à confronter à la fenêtre de changement prévue.

## Trouver la source

```bash
cat /proc/sys/kernel/random/boot_id
journalctl --list-boots
python3 -m json.tool /var/lib/inquisitor/baseline/kernel.json
```

La première commande donne l'identifiant courant, que la baseline ne contient que sous forme d'empreinte. `journalctl --list-boots` date les démarrages et dit donc quand le changement a eu lieu. La baseline donne la date de capture par la date du fichier.

## Faux positif

Un redémarrage planifié laisse cette série à 1 jusqu'à la prochaine capture. Recapturez après l'opération : `inquisitor baseline --collector kernel`.
