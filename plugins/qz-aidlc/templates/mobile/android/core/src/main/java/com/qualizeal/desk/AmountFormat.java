package com.qualizeal.desk;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Money as the desk writes it: two places, a dot, whatever the phone's language, rounded from the exact binary value
 * the way the desk's Python does. Plain Java, called from Kotlin.
 */
public final class AmountFormat {
    private AmountFormat() {}

    public static String twoPlaces(double amount) {
        if (Double.isNaN(amount) || Double.isInfinite(amount)) {
            throw new IllegalArgumentException("not an amount: " + amount);
        }
        return new BigDecimal(amount).setScale(2, RoundingMode.HALF_EVEN).toPlainString();
    }
}
