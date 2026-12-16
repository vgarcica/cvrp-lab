package Auxiliary;

import java.util.Random;

/**
 * Semilla común de cvrp-lab para AILS-II (no forma parte del código original).
 * compilar_rivales.sh sustituye cada "new Random()" del código original por
 * "new Random(Auxiliary.Semilla.siguiente())": todos los generadores derivan de una semilla base
 * fijada con -seed, en el orden (determinista) en que se crean. Sin -seed, la base sale del reloj,
 * como en el original.
 */
public final class Semilla {
	private static long base = System.nanoTime();
	private static long contador = 0;

	private Semilla() {}

	public static synchronized void fijar(long semilla) { base = semilla; contador = 0; }

	public static synchronized long siguiente() {
		long s = base * 1_000_003L + (contador++) * 7_919L;
		return new Random(s).nextLong();
	}
}
