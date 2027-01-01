#include <iostream>
#include <sstream>
#include <cmath>
#include <tuple>
#include <string>
#include <algorithm>
#include <limits>
#include <iomanip>

const static unsigned int MAX_ENCODE_LENGTH = 64;
const static unsigned int MAX_DECODE_LENGTH = 64;

/**
 * @brief Performs arithmetic encoding on a binary string
 *
 * This function implements the adaptive arithmetic encoding algorithm
 *
 * @param input The binary string to be encoded, can only contain '0' and '1'
 * @return std::tuple<std::string, long double> Returns the encoded binary string and the frequency of '0' occurrence
 */
static std::tuple<std::string, long double> Encode(const std::string& input)
{
	long double Qe = (long double)std::count(input.begin(), input.end(), '0') / input.length();

	long double C = 0.0L, A = 1.0L;
	for (auto& c : input) {
		if (c == '0') {
			A *= Qe;
		}
		else if (c == '1') {
			C += A * Qe;
			A *= 1.0L - Qe;
		}
	}

	std::string resultBin;
	long double E = C + A;
	long double low = 0.0L, high = 1.0L;

	for (int i = 0; i < MAX_ENCODE_LENGTH; ++i) {
		long double mid = (low + high) / 2.0L;
		if (mid < C) {
			resultBin.push_back('1');
			low = mid;
		}
		else if (mid >= E) {
			resultBin.push_back('0');
			high = mid;
		}
		else {
			resultBin.push_back('1');
			break;
		}
	}

	return std::make_tuple(resultBin, Qe);
}

/**
 * @brief Performs arithmetic decoding on a binary string
 *
 * This function implements the adaptive arithmetic decoding algorithm
 *
 * @param input The binary string to be decoded, can only contain '0' and '1'
 * @param Qe The frequency of '0' occurrence
 * @return std::string Returns the decoded binary string
 */
static std::string Decode(const std::string& input, unsigned int originLen, long double Qe)
{
	long double C = 0.0L;
	long double weight = 0.5L;
	for (char bit : input) {
		if (bit == '1') {
			C += weight;
		}
		weight *= 0.5L;
	}
	long double A = 1.0L;

	std::string resultBin;

	for (unsigned int i = 0; i < originLen; ++i) {
		if (0.0L <= C && C < A * Qe) {
			resultBin.push_back('0');
			A *= Qe;
		}
		else {
			resultBin.push_back('1');
			C -= A * Qe;
			A *= 1.0L - Qe;
		}
	}

	return resultBin;
}

int main(int argc, char* argv[])
{
	if (argc != 3 && argc != 5) {
		std::cerr << "Arguments should be:" << std::endl;
		std::cerr << "1. <mode>: 'enc' for encoding or 'dec' for decoding" << std::endl;
		std::cerr << "2. <input>: Input string of 0s and 1s" << std::endl;
		std::cerr << "3. <optional>: LPS frequency" << std::endl;
		std::cerr << "4. <optional>: Length of the original string" << std::endl;
		exit(EXIT_FAILURE);
	}

	std::string input = argv[2];

	// Check if input is empty
	if (input.length() == 0) {
		std::cerr << "Empty input" << std::endl;
		exit(EXIT_FAILURE);
	}

	// Check if input is binary
	for (auto& c : input) {
		if (c != '0' && c != '1') {
			std::cerr << "Invalid input: " << input << std::endl;
			exit(EXIT_FAILURE);
		}
	}

	// Check the codec mode
	if (strcmp(argv[1], "enc") == 0) {
		auto [resultBin, Qe] = Encode(input);
		std::cout << "Encoded binary string: " << resultBin << std::endl;
		std::cout << "LPS frequency: " << Qe << std::endl;
	}
	else if (strcmp(argv[1], "dec") == 0) {
		if (argc != 5) {
			std::cerr << "Missing LPS frequency or length of the original string" << std::endl;
			exit(EXIT_FAILURE);
		}
		auto [Qe, originLen] = std::make_tuple(static_cast<long double>(std::stold(argv[3])), std::stol(argv[4]));
		auto resultBin = Decode(input, originLen, Qe);
		std::cout << "Decoded binary string: " << resultBin << std::endl;
	}
	else {
		std::cerr << "Unsupported mode" << std::endl;
		exit(EXIT_FAILURE);
	}

	return 0;
}
