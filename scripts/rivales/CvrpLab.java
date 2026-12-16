package SearchMethod;

import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.List;

import Data.Instance;

/**
 * Envoltorio de cvrp-lab para AILS-II (no forma parte del código original).
 * Acepta los mismos argumentos que AILSII más:
 *   -out  ruta   fichero donde se escribe la mejor solución (formato CVRPLIB: "Route #k: ..." y "Cost ...")
 *   -seed n      semilla de todos los generadores aleatorios (ver Auxiliary/Semilla.java)
 * El original no fija semilla y no escribe la solución final; ambas cosas son necesarias para validar
 * la solución con el evaluador propio y para repetir ejecuciones.
 */
public class CvrpLab {
	public static void main(String[] args) throws Exception {
		String out = null;
		List<String> resto = new ArrayList<String>();
		for (int i = 0; i < args.length; i++) {
			if (args[i].equals("-out") && i + 1 < args.length) { out = args[++i]; }
			else if (args[i].equals("-seed") && i + 1 < args.length) { Auxiliary.Semilla.fijar(Long.parseLong(args[++i])); }
			else { resto.add(args[i]); }
		}
		InputParameters reader = new InputParameters();
		reader.readingInput(resto.toArray(new String[0]));
		Instance instance = new Instance(reader);
		AILSII ails = new AILSII(instance, reader);
		ails.search();
		String sol = ails.getBestSolution().toString();
		if (out != null) {
			try (PrintWriter w = new PrintWriter(out, "UTF-8")) { w.print(sol); }
		} else {
			System.out.print(sol);
		}
		System.out.println("CVRPLAB_FIN coste=" + ails.getBestF() + " iteraciones=" + ails.getIterator());
	}
}
