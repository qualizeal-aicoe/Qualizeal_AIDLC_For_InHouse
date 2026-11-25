package com.qualizeal.desk;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertThrows;

import org.junit.Test;

public class AmountFormatTest {
    @Test
    public void amountsHaveTwoPlacesAndADotInEveryLanguage() {
        java.util.Locale before = java.util.Locale.getDefault();
        try {
            java.util.Locale.setDefault(java.util.Locale.GERMANY);
            assertEquals("42.50", AmountFormat.twoPlaces(42.5));
            assertEquals("300.00", AmountFormat.twoPlaces(300));
            assertEquals("0.01", AmountFormat.twoPlaces(0.005));
        } finally {
            java.util.Locale.setDefault(before);
        }
    }

    @Test
    public void somethingThatIsNotAnAmountIsRefused() {
        assertThrows(IllegalArgumentException.class, () -> AmountFormat.twoPlaces(Double.NaN));
    }
}
