(() => {
  const minimo = document.getElementById("preco-min");
  const maximo = document.getElementById("preco-max");
  const saidaMin = document.getElementById("min-output");
  const saidaMax = document.getElementById("max-output");
  if (!minimo || !maximo || !saidaMin || !saidaMax) return;

  const formatar = (valor) => Number(valor).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL"
  });
  const atualizar = (alterado) => {
    const passo = Number(minimo.step);
    if (Number(minimo.value) >= Number(maximo.value)) {
      if (alterado === minimo) {
        minimo.value = String(Math.max(Number(minimo.min), Number(maximo.value) - passo));
      } else {
        maximo.value = String(Math.min(Number(maximo.max), Number(minimo.value) + passo));
      }
    }
    saidaMin.value = formatar(minimo.value);
    saidaMax.value = formatar(maximo.value);
  };
  minimo.addEventListener("input", () => atualizar(minimo));
  maximo.addEventListener("input", () => atualizar(maximo));
  atualizar(null);
})();
