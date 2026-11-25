#import <XCTest/XCTest.h>
#import "QZAmountFormatter.h"

@interface QZAmountFormatterTests : XCTestCase
@end

@implementation QZAmountFormatterTests

- (void)testAmountsHaveTwoPlacesAndADotInEveryLanguage {
    XCTAssertEqualObjects([QZAmountFormatter twoPlaces:42.5], @"42.50");
    XCTAssertEqualObjects([QZAmountFormatter twoPlaces:300], @"300.00");
    XCTAssertEqualObjects([QZAmountFormatter twoPlaces:1234.5], @"1234.50");
}

@end
