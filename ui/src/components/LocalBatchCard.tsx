// Abrir um lote numa pasta do servidor, lido no lugar (capacidade local_batches): um
// compartilhamento da rede montado no servidor ou um bucket do Cloud Storage montado no
// Cloud Run, sempre dentro de allowed_roots. A trava de cada caixa fica no nome de quem abre.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { getSession, json } from "../api/client";
import { keys, useProfiles } from "../api/hooks";
import type { BatchStatus } from "../api/types";
import { boxLockedFrom } from "../lib/boxLocks";
import { navigate } from "../router";
import { Card, ErrorBox, Loading } from "./ui";

export function LocalBatchCard() {
  const profiles = useProfiles();
  const qc = useQueryClient();
  const [path, setPath] = useState("");
  const [profileId, setProfileId] = useState("");
  const [station, setStation] = useState("");

  const list = profiles.data ?? [];
  const chosen = profileId || (list.some((p) => p.id === "sos-piloto") ? "sos-piloto" : (list[0]?.id ?? ""));
  const stations = (list.find((p) => p.id === chosen)?.stations ?? []).filter((s) => s.id);

  const open = useMutation({
    mutationFn: (takeOver: boolean) =>
      json<BatchStatus>("/local-batches", "POST", {
        path: path.trim(),
        profile_id: chosen,
        ...(station ? { station_id: station } : {}),
        ...(takeOver ? { take_over: true } : {}),
        ...(getSession().reviewer ? { reviewer: getSession().reviewer } : {}),
      }),
    onSuccess: (status) => {
      void qc.invalidateQueries({ queryKey: keys.batches });
      navigate({ name: "batch", id: status.id });
    },
  });

  const locked = boxLockedFrom(open.error);

  return (
    <Card title="Abrir lote">
      <p className="small muted">
        Pasta do servidor (compartilhamento da rede ou bucket montado), lida no lugar e só para leitura:
        nada é copiado nem alterado. O lote corrigido vai para a pasta de saída do servidor.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (path.trim()) open.mutate(false);
        }}
      >
        <label>
          Pasta do lote
          <input
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder="/mnt/lotes/0412"
            aria-label="Pasta do lote"
            spellCheck={false}
          />
        </label>
        <label>
          Perfil
          {profiles.isLoading ? (
            <Loading />
          ) : (
            <select value={chosen} onChange={(e) => setProfileId(e.target.value)}>
              {list.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          )}
        </label>
        {stations.length > 0 && (
          <label>
            Estação (quando o arquivo não diz de qual digitalizadora veio)
            <select value={station} onChange={(e) => setStation(e.target.value)}>
              <option value="">Estação padrão do servidor</option>
              {stations.map((s) => (
                <option key={s.id} value={s.id}>{s.location}</option>
              ))}
            </select>
          </label>
        )}
        {locked ? (
          <div className="warning" role="alert">
            <ul className="plain">
              {locked.locks.map((lock) => (
                <li key={lock.box}>{lock.message}</li>
              ))}
            </ul>
            {locked.can_take_over ? (
              <>
                <p className="small">Assumir fica registrado com o seu nome, na trava e no histórico das travas.</p>
                <button type="button" onClick={() => open.mutate(true)} disabled={open.isPending}>
                  Assumir a caixa
                </button>
              </>
            ) : (
              <p className="small">Escolha outra caixa ou espere a conferência terminar.</p>
            )}
          </div>
        ) : (
          <ErrorBox error={open.error} />
        )}
        <button className="primary" disabled={!path.trim() || open.isPending}>
          {open.isPending ? "Abrindo…" : "Analisar lote"}
        </button>
      </form>
    </Card>
  );
}
