#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

/// Money as the desk writes it: two places and a dot, whatever the phone's language. In Objective-C, as much existing
/// client code is; Swift calls it through the bridging header.
@interface QZAmountFormatter : NSObject
+ (NSString *)twoPlaces:(double)amount;
@end

NS_ASSUME_NONNULL_END
