#import "QZAmountFormatter.h"

@implementation QZAmountFormatter

+ (NSString *)twoPlaces:(double)amount {
    NSNumberFormatter *f = [[NSNumberFormatter alloc] init];
    f.locale = [NSLocale localeWithLocaleIdentifier:@"en_US_POSIX"];
    f.numberStyle = NSNumberFormatterDecimalStyle;
    f.usesGroupingSeparator = NO;
    f.minimumFractionDigits = 2;
    f.maximumFractionDigits = 2;
    f.roundingMode = NSNumberFormatterRoundHalfEven;
    return [f stringFromNumber:@(amount)] ?: @"0.00";
}

@end
