# inquisitor_process_exe_replaced

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le lien `/proc/PID/exe` de chaque processus, que le noyau suffixe par ` (deleted)` quand le fichier a été délié du disque, dans le cas où le chemin pointé existe quand même encore. La valeur compte les processus qui tournent sur un ancien inode alors qu'un nouveau fichier a repris la place : c'est exactement ce que produit une mise à jour de paquet, dpkg déliant l'ancien exécutable avant d'en poser un neuf au même chemin. Le processus n'est pas suspect, il est périmé : il lui manque le correctif que la mise à jour vient d'installer. Seule l'existence du chemin est vérifiée, jamais son contenu. Un chemin illisible, c'est-à-dire une erreur de `stat` autre qu'un fichier absent, est compté ici comme encore présent : un redémarrage manqué coûte moins cher qu'une intrusion inventée. Les processus dont le chemin a réellement disparu partent dans [`inquisitor_process_exe_deleted`](inquisitor_process_exe_deleted.md), et les exécutables lancés depuis un descripteur mémoire anonyme dans [`inquisitor_process_memfd_exec`](inquisitor_process_memfd_exec.md) : les trois compteurs sont disjoints.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle mesure l'hygiène des correctifs, à la manière de ce que signale `needrestart`, pas une intrusion. Suivez-la à la main après chaque fenêtre de mise à jour, et surtout en dehors d'elles :

```promql
inquisitor_process_exe_replaced
```

## Trouver la source

```bash
inquisitor --verbose show --collector process
journalctl -u inquisitor@fast.service --since -1h | grep "replaced on disk"
ls -l /proc/<pid>/exe
systemctl status <pid>
```

La ligne de journal `executable was replaced on disk, restart the service to drop the old inode` est informationnelle : elle n'apparaît qu'avec `--verbose`, que le wrapper `/usr/libexec/inquisitor/inquisitor-run` ne passe pas. Rejouez donc le collecteur à la main pour obtenir le PID, le `comm` et la cible du lien `exe` de chaque processus compté. La lecture du lien confirme le constat sans faire confiance à l'agent : le ` (deleted)` est visible en fin de cible, et le chemin, lui, répond toujours. `systemctl status <pid>` donne l'unité à redémarrer.

Le même décompte s'obtient sans l'agent, directement depuis `/proc` :

```bash
for p in /proc/[0-9]*; do t=$(readlink "$p/exe" 2>/dev/null); case "$t" in *" (deleted)") [ -e "${t% (deleted)}" ] && echo "$p -> $t";; esac; done
```

Chaque ligne affichée est un processus compté dans la métrique. Le remède est le redémarrage des services concernés, `systemctl restart <unite>`, ou un redémarrage complet de l'hôte après une mise à jour du noyau ou de systemd. La série redescend au run suivant, donc dans la minute.

## Ce qui fait monter la série

Une mise à jour de paquet pendant que les démons tournent, dans l'immense majorité des cas. Sur une machine fraîchement mise à jour, les habitués sont `systemd-logind`, `systemd-machined`, `virtlogd`, `agetty` et `qemu-system-x86_64`. Recoupez la date avec le journal de dpkg :

```bash
grep " upgrade " /var/log/dpkg.log | tail
```

Une valeur qui monte en dehors de toute fenêtre de mise à jour se vérifie, et c'est la raison pour laquelle ce compteur est exposé et journalisé au lieu d'être ignoré. Un binaire en cours d'exécution ne peut pas être écrasé en place, le noyau refusant l'écriture par un `Text file busy` : un attaquant qui veut maquiller son propre exécutable doit le délier puis le recréer au même chemin, et il atterrit donc ici plutôt que dans `inquisitor_process_exe_deleted`. Le chemin existe de nouveau, mais son contenu n'est pas forcément celui d'origine, et ce compteur-ci ne regarde pas le contenu. C'est [`inquisitor_packages_dpkg_modified_files`](../packages/inquisitor_packages_dpkg_modified_files.md), alimentée par `dpkg -V` sur le tier `daily`, qui répond sur le contenu d'un fichier empaqueté.

## Faux positif

Aucun faux positif connu : la série ne lève aucune anomalie et ne fait que constater un redémarrage en attente. Si elle reste non nulle, c'est qu'un service n'a pas été redémarré, pas que la détection est trop large.
